"""Update stored niche tags after taxonomy changes without rewriting evidence chunks."""

from __future__ import annotations

from sqlalchemy import select

from .database import CardRow, SessionLocal
from .models import IdeaCard
from .taxonomy import infer_niche_tags


def main() -> None:
    changed = total = 0
    with SessionLocal.begin() as session:
        for row in session.scalars(select(CardRow)).all():
            total += 1
            card = IdeaCard(
                id=row.id, name=row.name, summary=row.summary, problem=row.problem,
                customer=row.customer, niche_tags=row.niche_tags, stage=row.stage,
                funding_usd=row.funding_usd, source=row.source, url=row.url,
                published_at=row.published_at, fetched_at=row.fetched_at, text=row.text,
            )
            tags = infer_niche_tags(card)
            if tags != row.niche_tags:
                row.niche_tags = tags
                changed += 1
    print(f"reclassified={changed} cards={total}")


if __name__ == "__main__":
    main()
