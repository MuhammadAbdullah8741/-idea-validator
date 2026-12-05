from scouts.devto import article_to_card
from scouts.stackexchange import question_to_card


def test_dev_article_keeps_source_and_attribution() -> None:
    card = article_to_card({
        "id": 42, "title": "A &amp; B", "description": "A study app for teams",
        "url": "https://dev.to/member/a-and-b", "tag_list": ["showdev", "education"],
        "user": {"name": "Member"}, "published_at": "2026-12-01T00:00:00Z",
    })
    assert card is not None
    assert card.id == "devto_42"
    assert card.source == "devto"
    assert card.name == "A & B"
    assert "By Member on DEV" in card.text
    assert article_to_card({"id": 42, "title": "Missing URL"}) is None


def test_stack_question_keeps_body_and_author_credit() -> None:
    card = question_to_card({
        "question_id": 9, "title": "How to plan &amp; track work?",
        "body": "<p>Our team loses <strong>decisions</strong> in chat.</p>",
        "link": "https://softwareengineering.stackexchange.com/questions/9/example",
        "tags": ["project-management"], "owner": {"display_name": "Member"},
        "creation_date": 1_700_000_000,
    }, "softwareengineering")
    assert card is not None
    assert card.id == "stackexchange_softwareengineering_9"
    assert card.problem == "Our team loses decisions in chat."
    assert "CC BY-SA" in card.text
    assert "Member" in card.text
    assert question_to_card({"question_id": 9, "title": "Closed", "link": str(card.url),
                             "closed_date": 1}, "softwareengineering") is None
