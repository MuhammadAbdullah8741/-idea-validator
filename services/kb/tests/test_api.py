from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def card(card_id: str, name: str, text: str, url: str, niche: str) -> dict:
    return {
        "id": card_id,
        "name": name,
        "summary": text,
        "problem": text,
        "customer": "university students",
        "niche_tags": [niche],
        "stage": "launched",
        "funding_usd": None,
        "source": "hackernews",
        "url": url,
        "published_at": "2026-10-01T00:00:00Z",
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "text": text,
    }


def test_ingestion_is_repeatable_and_search_returns_evidence_ids() -> None:
    payload = {
        "cards": [
            card(
                "card_study",
                "Study Circle Matcher",
                "Students struggle to find compatible study groups and schedules.",
                "https://example.test/study",
                "education",
            ),
            card(
                "card_security",
                "Image Scanner",
                "Developers scan container images for vulnerable packages.",
                "https://example.test/security",
                "devtools",
            ),
        ]
    }
    first = client.post("/ingest", json=payload)
    second = client.post("/ingest", json=payload)
    assert first.status_code == 200
    assert first.json()["added"] == 2
    assert second.json()["unchanged"] == 2

    response = client.post(
        "/search",
        json={
            "query": "students need study groups",
            "filters": {"niche": "education"},
            "limit": 5,
        },
    )
    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["card_id"] == "card_study"
    assert result["evidence_id"].startswith("card_study#c")


def test_updated_content_replaces_chunks_without_duplicates() -> None:
    initial = card(
        "card_update",
        "Planning Tool",
        "Students need planning help.",
        "https://example.test/update",
        "education",
    )
    client.post("/ingest", json={"cards": [initial]})
    initial["text"] = "Students need detailed planning and deadline reminders."
    initial["summary"] = initial["text"]
    result = client.post("/ingest", json={"cards": [initial]})
    assert result.json()["updated"] == 1
    coverage = client.get("/coverage").json()
    assert coverage["cards"] >= 1
    assert coverage["chunks"] >= coverage["cards"]


def test_ingestion_infers_niche_when_source_has_no_tags() -> None:
    untagged = card(
        "card_untagged", "API Debugger", "Developers debug API requests.",
        "https://example.test/untagged", "devtools",
    )
    untagged["niche_tags"] = []
    response = client.post("/ingest", json={"cards": [untagged]})
    assert response.status_code == 200
    result = client.post(
        "/search", json={"query": "API debugging", "filters": {"niche": "devtools"}, "limit": 5}
    ).json()["results"]
    assert any(item["card_id"] == "card_untagged" for item in result)


def test_card_export_preserves_fields_needed_for_restore() -> None:
    source = card(
        "card_export", "Export Check", "Full public card text for restoration.",
        "https://example.test/export", "devtools",
    )
    assert client.post("/ingest", json={"cards": [source]}).status_code == 200
    exported = client.get("/cards", params={"limit": 100}).json()
    restored = next(item for item in exported if item["id"] == "card_export")
    for field in ("text", "stage", "funding_usd", "fetched_at", "source", "url"):
        assert field in restored
    assert restored["text"] == source["text"]


def test_raw_source_tags_gain_canonical_niche() -> None:
    source = card(
        "card_ci", "Slow CI builds", "Developers wait for continuous integration builds.",
        "https://example.test/ci", "continuous-integration",
    )
    assert client.post("/ingest", json={"cards": [source]}).status_code == 200
    exported = client.get("/cards", params={"limit": 100}).json()
    tags = next(item["niche_tags"] for item in exported if item["id"] == "card_ci")
    assert "continuous-integration" in tags
    assert "devtools" in tags


def test_search_prefers_query_coverage_and_returns_distinct_cards() -> None:
    relevant = card(
        "card_meeting_actions", "Meeting notes and action item tracker",
        "Remote teams track meeting notes and action items.",
        "https://example.test/meeting-actions", "productivity",
    )
    relevant["text"] = (relevant["text"] + " ") * 30
    weak = card(
        "card_annual_meeting", "Annual shareholder meeting",
        "A company scheduled its annual shareholder meeting.",
        "https://example.test/annual-meeting", "productivity",
    )
    assert client.post("/ingest", json={"cards": [relevant, weak]}).status_code == 200
    results = client.post(
        "/search", json={"query": "meeting notes and action item tracking", "limit": 5}
    ).json()["results"]
    assert results[0]["card_id"] == "card_meeting_actions"
    assert len({item["card_id"] for item in results}) == len(results)
