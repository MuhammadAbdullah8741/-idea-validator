from __future__ import annotations

import re
from collections import Counter, defaultdict
from datetime import datetime, timezone

from .models import AnalyseRequest, AnalyseResponse, AnalysisCard, NicheResult


TAXONOMY = {
    "education": {
        "student",
        "study",
        "teacher",
        "course",
        "school",
        "college",
        "learning",
    },
    "devtools": {
        "developer",
        "api",
        "code",
        "github",
        "container",
        "ci",
        "debug",
        "python",
    },
    "fintech": {"payment", "invoice", "finance", "expense", "bank", "accounting"},
    "productivity": {
        "meeting",
        "task",
        "focus",
        "workflow",
        "team",
        "calendar",
        "planning",
    },
    "health": {"patient", "clinic", "fitness", "medication", "health", "doctor"},
    "ecommerce": {"store", "seller", "inventory", "retail", "product", "shop"},
    "creator-tools": {
        "creator",
        "podcast",
        "video",
        "audience",
        "newsletter",
        "content",
    },
}
GAP_WORDS = re.compile(
    r"\b(need|needs|wish|struggle|problem|pain|slow|manual|difficult|missing|cannot|can't)\b",
    re.IGNORECASE,
)


def classify(card: AnalysisCard) -> str:
    text = " ".join(
        [card.name, card.summary, card.problem, card.customer, *card.niche_tags]
    ).lower()
    scores = {
        niche: sum(1 for keyword in keywords if keyword in text)
        for niche, keywords in TAXONOMY.items()
    }
    best = max(scores, key=scores.get)
    if scores[best] > 0:
        return best
    return card.niche_tags[0].lower() if card.niche_tags else "other"


def month_keys(months: int, now: datetime) -> list[str]:
    year, month = now.year, now.month
    values: list[str] = []
    for offset in range(months - 1, -1, -1):
        absolute = year * 12 + month - 1 - offset
        values.append(f"{absolute // 12:04d}-{absolute % 12 + 1:02d}")
    return values


def linear_slope(values: list[int]) -> float:
    count = len(values)
    if count < 2:
        return 0.0
    mean_x = (count - 1) / 2
    mean_y = sum(values) / count
    numerator = sum((x - mean_x) * (value - mean_y) for x, value in enumerate(values))
    denominator = sum((x - mean_x) ** 2 for x in range(count))
    return numerator / denominator if denominator else 0.0


def gap_phrases(cards: list[AnalysisCard]) -> list[str]:
    candidates: Counter[str] = Counter()
    for card in cards:
        for raw in re.split(r"[.!?\n]+", f"{card.summary}. {card.problem}"):
            phrase = " ".join(raw.split())
            if 15 <= len(phrase) <= 180 and GAP_WORDS.search(phrase):
                candidates[phrase] += 1
    return [phrase for phrase, _ in candidates.most_common(5)]


def analyse(request: AnalyseRequest, now: datetime | None = None) -> AnalyseResponse:
    now = now or datetime.now(timezone.utc)
    months = month_keys(request.months, now)
    grouped: dict[str, list[AnalysisCard]] = defaultdict(list)
    for card in request.cards:
        grouped[classify(card)].append(card)

    results: list[NicheResult] = []
    for niche, cards in grouped.items():
        counts = {month: 0 for month in months}
        for card in cards:
            if card.published_at:
                key = card.published_at.strftime("%Y-%m")
                if key in counts:
                    counts[key] += 1
        slope = linear_slope(list(counts.values()))
        source_count = len({card.source for card in cards})
        if len(cards) >= 20 and source_count >= 3 and slope <= 0.2:
            status = "saturated"
        elif slope >= 0.5:
            status = "rising"
        else:
            status = "flat"
        results.append(
            NicheResult(
                name=niche,
                card_count=len(cards),
                source_count=source_count,
                monthly_counts=counts,
                trend_slope=round(slope, 4),
                status=status,
                gaps=gap_phrases(cards),
            )
        )
    results.sort(
        key=lambda item: (item.status == "rising", item.card_count), reverse=True
    )
    return AnalyseResponse(
        analysed_cards=len(request.cards),
        niches=results,
        generated_at=now,
    )
