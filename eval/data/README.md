# Public IdeaCard snapshot

`cards-snapshot.jsonl` contains 1,555 public IdeaCards collected on 4 December 2026
through the project's Tool Layer. The companion manifest records counts by source and
the SHA-256 digest of the JSONL file. The snapshot has 602 Hacker News stories, 499
DEV articles, and 454 Software Engineering Stack Exchange questions. Each card keeps
its source URL and relevant author credit. Stack Exchange card text also includes
the CC BY-SA attribution line.

This is source data, not training labels or private user records. The original posts
remain subject to their providers' terms and licenses. In particular, Stack Exchange
question content is [CC BY-SA licensed](https://stackoverflow.com/help/licensing).
The [DEV API](https://developers.forem.com/api/v1) and [Stack Exchange API](https://api.stackexchange.com/docs/questions)
are the two public API interfaces used for the additional sources.

Restore to a running Knowledge Base with:

```powershell
.venv\Scripts\python.exe -m scripts.kb_snapshot restore eval\data\cards-snapshot.jsonl --kb-url http://localhost:8002
```

The restore verifies the manifest digest and is repeatable. Re-export after a source
refresh so the checked-in snapshot matches the reported corpus:

```powershell
.venv\Scripts\python.exe -m scripts.kb_snapshot export-url eval\data\cards-snapshot.jsonl --kb-url http://localhost:8002
```
