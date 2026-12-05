from datetime import datetime, timezone

from app.analysis import analyse, classify
from app.models import AnalyseRequest, AnalysisCard


def card(
    card_id: str,
    text: str,
    published_at: str,
    source: str = "hackernews",
) -> AnalysisCard:
    return AnalysisCard(
        id=card_id,
        name=text,
        summary=text,
        problem=text,
        customer="students",
        niche_tags=[],
        source=source,
        url=f"https://example.test/{card_id}",
        published_at=datetime.fromisoformat(published_at),
    )


def test_classifier_uses_controlled_taxonomy() -> None:
    item = card(
        "one", "Students need a better study planner", "2026-11-01T00:00:00+00:00"
    )
    assert classify(item) == "education"


def test_rising_niche_and_gap_are_reported() -> None:
    cards = [
        card(
            "a",
            "Students struggle to organise course work",
            "2026-09-01T00:00:00+00:00",
        ),
        card("b", "Students need a study planner", "2026-10-01T00:00:00+00:00"),
        card("c", "Teachers need faster course feedback", "2026-10-10T00:00:00+00:00"),
        card("d", "College teams need study groups", "2026-11-01T00:00:00+00:00"),
        card("e", "Students struggle with deadlines", "2026-11-05T00:00:00+00:00"),
        card("f", "Learning schedules are difficult", "2026-11-10T00:00:00+00:00"),
    ]
    result = analyse(
        AnalyseRequest(cards=cards, months=3),
        now=datetime(2026, 11, 30, tzinfo=timezone.utc),
    )
    education = next(item for item in result.niches if item.name == "education")
    assert education.status == "rising"
    assert education.monthly_counts == {"2026-09": 1, "2026-10": 2, "2026-11": 3}
    assert education.gaps


def test_no_cards_returns_empty_analysis() -> None:
    result = analyse(
        AnalyseRequest(cards=[], months=6),
        now=datetime(2026, 11, 30, tzinfo=timezone.utc),
    )
    assert result.analysed_cards == 0
    assert result.niches == []
