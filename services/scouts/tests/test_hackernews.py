from scouts.hackernews import clean_html, story_to_card


def test_story_becomes_traceable_idea_card() -> None:
    card = story_to_card(
        {
            "id": 42,
            "title": "Show HN: A study planning tool",
            "text": "Students <b>struggle</b> with planning.",
            "time": 1_700_000_000,
        }
    )
    assert card is not None
    assert card.id == "hn_42"
    assert card.source == "hackernews"
    assert "Students struggle" in card.text
    assert str(card.url) == "https://news.ycombinator.com/item?id=42"


def test_deleted_story_is_ignored() -> None:
    assert story_to_card({"id": 9, "title": "Gone", "deleted": True}) is None


def test_html_cleaning_is_deterministic() -> None:
    assert clean_html("A <p>small &amp; useful</p> tool") == "A small & useful tool"
