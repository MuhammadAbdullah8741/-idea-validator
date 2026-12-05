from __future__ import annotations

from collections import Counter
from uuid import uuid4

from sqlalchemy import func, select

from .database import CardRow, ChunkRow, IngestionRunRow, SessionLocal
from .models import (
    CardExport,
    CoverageResponse,
    EvidenceItem,
    IdeaCard,
    IngestRequest,
    IngestResult,
    SearchRequest,
    SearchResponse,
)
from .retrieval import (
    bm25_score,
    chunk_text,
    content_hash,
    cosine_similarity,
    hash_embedding,
    lexical_counts,
    query_terms,
    token_counts,
)
from .taxonomy import infer_niche_tags


class KnowledgeStore:
    def ingest(self, request: IngestRequest) -> IngestResult:
        added = updated = unchanged = chunks_written = 0
        run_id = f"ingest_{uuid4().hex[:12]}"
        with SessionLocal.begin() as session:
            for card in request.cards:
                url = str(card.url)
                digest = content_hash(
                    "ingestion@v2", card.name, card.summary, card.problem, card.text
                )
                existing = session.scalar(
                    select(CardRow).where(
                        (CardRow.id == card.id) | (CardRow.url == url)
                    )
                )
                if existing and existing.content_hash == digest:
                    unchanged += 1
                    continue
                if existing:
                    row = existing
                    row.chunks.clear()
                    updated += 1
                else:
                    row = CardRow(id=card.id)
                    session.add(row)
                    added += 1
                self._copy_card(row, card, digest)
                combined = "\n".join(
                    part
                    for part in (
                        card.name,
                        card.summary,
                        card.problem,
                        card.customer,
                        card.text,
                    )
                    if part
                )
                pieces = chunk_text(combined)
                for ordinal, text in enumerate(pieces):
                    row.chunks.append(
                        ChunkRow(
                            id=f"{row.id}#c{ordinal}",
                            card_id=row.id,
                            ordinal=ordinal,
                            text=text,
                            token_counts=token_counts(text),
                            embedding=hash_embedding(text),
                        )
                    )
                chunks_written += len(pieces)
            result = IngestResult(
                run_id=run_id,
                received=len(request.cards),
                added=added,
                updated=updated,
                unchanged=unchanged,
                chunks_written=chunks_written,
            )
            session.add(
                IngestionRunRow(
                    source_run_id=request.source_run_id,
                    **result.model_dump(),
                )
            )
        return result

    @staticmethod
    def _copy_card(row: CardRow, card: IdeaCard, digest: str) -> None:
        row.name = card.name
        row.summary = card.summary
        row.problem = card.problem
        row.customer = card.customer
        row.niche_tags = infer_niche_tags(card)
        row.stage = card.stage
        row.funding_usd = card.funding_usd
        row.source = card.source
        row.url = str(card.url)
        row.published_at = card.published_at
        row.fetched_at = card.fetched_at
        row.text = card.text
        row.content_hash = digest

    def search(self, request: SearchRequest) -> SearchResponse:
        query_vector = hash_embedding(request.query)
        terms = query_terms(request.query)
        with SessionLocal() as session:
            statement = select(ChunkRow, CardRow).join(CardRow)
            filters = request.filters
            if filters.source:
                statement = statement.where(CardRow.source == filters.source)
            if filters.published_after:
                statement = statement.where(
                    CardRow.published_at >= filters.published_after
                )
            rows = session.execute(statement).all()

            candidates = [
                (chunk, card, lexical_counts(chunk.text))
                for chunk, card in rows
                if not filters.niche or filters.niche.lower() in {
                    tag.lower() for tag in card.niche_tags
                }
            ]
            document_frequency: Counter[str] = Counter()
            for _, _, counts in candidates:
                document_frequency.update(term for term in terms if counts.get(term, 0))
            average_length = (
                sum(sum(counts.values()) for _, _, counts in candidates) / len(candidates)
                if candidates else 1.0
            )
            ranked: list[EvidenceItem] = []
            for chunk, card, counts in candidates:
                lexical = bm25_score(
                    terms, counts, document_frequency, len(candidates), average_length
                )
                title_terms = lexical_counts(card.name)
                title_matches = sum(1 for term in terms if title_terms.get(term, 0))
                title_bonus = 0.8 * title_matches
                if not lexical and not title_bonus:
                    continue
                vector = cosine_similarity(query_vector, chunk.embedding)
                keyword = (lexical + title_bonus) / (lexical + title_bonus + 8)
                matched_terms = sum(
                    1 for term in terms if counts.get(term, 0) or title_terms.get(term, 0)
                )
                coverage = matched_terms / len(terms) if terms else 0.0
                score = min(
                    1.0,
                    keyword * (0.25 + 0.75 * coverage**2)
                    + 0.06 * title_matches / max(len(terms), 1)
                    + 0.005 * max(0.0, 2 * vector - 1),
                )
                ranked.append(
                    EvidenceItem(
                        evidence_id=chunk.id,
                        card_id=card.id,
                        card_name=card.name,
                        quote=chunk.text[:500],
                        source=card.source,
                        url=card.url,
                        published_at=card.published_at,
                        niche_tags=card.niche_tags,
                        score=round(score, 4),
                        keyword_score=round(keyword, 4),
                        vector_score=round(vector, 4),
                    )
                )
            ranked.sort(key=lambda item: (-item.score, item.card_id, item.evidence_id))
            unique_cards: list[EvidenceItem] = []
            seen_cards: set[str] = set()
            for item in ranked:
                if item.card_id not in seen_cards:
                    unique_cards.append(item)
                    seen_cards.add(item.card_id)
            return SearchResponse(
                query=request.query,
                results=unique_cards[: request.limit],
                total_candidates=len(seen_cards),
            )

    def coverage(self) -> CoverageResponse:
        with SessionLocal() as session:
            cards = session.scalars(select(CardRow)).all()
            source_counts = Counter(card.source for card in cards)
            niche_counts = Counter(tag for card in cards for tag in card.niche_tags)
            dates = [card.published_at for card in cards if card.published_at]
            return CoverageResponse(
                cards=len(cards),
                chunks=int(
                    session.scalar(select(func.count()).select_from(ChunkRow)) or 0
                ),
                sources=dict(source_counts),
                niches=dict(niche_counts),
                oldest_published_at=min(dates) if dates else None,
                newest_published_at=max(dates) if dates else None,
            )

    def export_cards(self, limit: int = 5000) -> list[CardExport]:
        with SessionLocal() as session:
            cards = session.scalars(
                select(CardRow).order_by(CardRow.fetched_at.desc()).limit(limit)
            ).all()
            return [
                CardExport(
                    id=card.id,
                    name=card.name,
                    summary=card.summary,
                    problem=card.problem,
                    customer=card.customer,
                    niche_tags=card.niche_tags,
                    stage=card.stage,
                    funding_usd=card.funding_usd,
                    source=card.source,
                    url=card.url,
                    published_at=card.published_at,
                    fetched_at=card.fetched_at,
                    text=card.text,
                )
                for card in cards
            ]


store = KnowledgeStore()
