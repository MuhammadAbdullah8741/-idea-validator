"""Export or restore the local Knowledge Base public card corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


FIELDS = (
    "id", "name", "summary", "problem", "customer", "niche_tags", "stage",
    "funding_usd", "source", "url", "published_at", "fetched_at", "text",
)


def export(database: Path, destination: Path) -> dict:
    with sqlite3.connect(f"file:{database.resolve()}?mode=ro", uri=True) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            f"SELECT {', '.join(FIELDS)} FROM kb_cards ORDER BY id"
        ).fetchall()
    cards = []
    for row in rows:
        card = dict(row)
        card["niche_tags"] = json.loads(card["niche_tags"])
        cards.append(card)
    return write_snapshot(cards, destination)


def export_url(kb_url: str, destination: Path) -> dict:
    base = kb_url.rstrip("/")
    with urllib.request.urlopen(f"{base}/coverage", timeout=120) as response:
        expected = json.load(response)["cards"]
    if expected > 10_000:
        raise ValueError("KB export endpoint is limited to 10,000 cards")
    with urllib.request.urlopen(f"{base}/cards?limit=10000", timeout=120) as response:
        cards = json.load(response)
    if len(cards) != expected:
        raise ValueError(f"KB export returned {len(cards)} of {expected} cards")
    for card in cards:
        missing = set(FIELDS) - card.keys()
        if missing:
            raise ValueError(f"KB export missing fields: {sorted(missing)}")
    return write_snapshot(cards, destination)


def write_snapshot(cards: list[dict], destination: Path) -> dict:
    cards.sort(key=lambda card: card["id"])
    payload = "".join(json.dumps(card, sort_keys=True, ensure_ascii=False) + "\n" for card in cards)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(payload.encode("utf-8"))
    manifest = {
        "format": "idea-validator-cards@v1",
        "exported_at": datetime.now(timezone.utc).isoformat(),
        "cards": len(cards),
        "sources": dict(sorted(Counter(card["source"] for card in cards).items())),
        "sha256": digest,
    }
    destination.with_suffix(".manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    return manifest


def restore(snapshot: Path, kb_url: str) -> dict:
    payload = snapshot.read_bytes()
    manifest = json.loads(snapshot.with_suffix(".manifest.json").read_text(encoding="utf-8"))
    if hashlib.sha256(payload).hexdigest() != manifest["sha256"]:
        raise ValueError("Snapshot checksum does not match its manifest")
    cards = [json.loads(line) for line in payload.splitlines() if line]
    if len(cards) != manifest["cards"]:
        raise ValueError("Snapshot card count does not match its manifest")
    results = []
    for start in range(0, len(cards), 500):
        request = urllib.request.Request(
            kb_url.rstrip("/") + "/ingest",
            data=json.dumps({"cards": cards[start:start + 500],
                             "source_run_id": f"snapshot-{manifest['sha256'][:12]}-{start}"}).encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urllib.request.urlopen(request, timeout=120) as response:
            results.append(json.load(response))
    return {"received": len(cards), "added": sum(item["added"] for item in results),
            "updated": sum(item["updated"] for item in results),
            "unchanged": sum(item["unchanged"] for item in results)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    backup = commands.add_parser("export")
    backup.add_argument("database", type=Path)
    backup.add_argument("snapshot", type=Path)
    remote_backup = commands.add_parser("export-url")
    remote_backup.add_argument("snapshot", type=Path)
    remote_backup.add_argument("--kb-url", default="http://localhost:8002")
    replay = commands.add_parser("restore")
    replay.add_argument("snapshot", type=Path)
    replay.add_argument("--kb-url", default="http://localhost:8002")
    args = parser.parse_args()
    if args.command == "export":
        result = export(args.database, args.snapshot)
    elif args.command == "export-url":
        result = export_url(args.kb_url, args.snapshot)
    else:
        result = restore(args.snapshot, args.kb_url)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
