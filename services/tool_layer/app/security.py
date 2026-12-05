from __future__ import annotations

import re
import json
import time
from collections import defaultdict, deque
from urllib.parse import urlparse


INJECTION_PATTERNS = [
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"ignore\s+(all\s+)?previous\s+instructions",
        r"system\s+prompt",
        r"you\s+are\s+(chatgpt|an?\s+assistant|a\s+language\s+model)",
        r"do\s+not\s+follow\s+(the\s+)?instructions",
        r"assistant\s*:",
        r"developer\s*:",
    )
]


def sanitize_untrusted_text(text: str) -> tuple[str, int]:
    kept: list[str] = []
    removed = 0
    for line in text.splitlines():
        if any(pattern.search(line) for pattern in INJECTION_PATTERNS):
            kept.append("[removed suspected prompt-injection instruction]")
            removed += 1
        else:
            kept.append(line)
    return "\n".join(kept), removed


def sanitize_untrusted_payload(text: str, content_type: str) -> tuple[str, int]:
    if "json" not in content_type.lower():
        return sanitize_untrusted_text(text)
    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return sanitize_untrusted_text(text)

    removed = 0

    def clean(value):
        nonlocal removed
        if isinstance(value, str) and any(
            pattern.search(value) for pattern in INJECTION_PATTERNS
        ):
            removed += 1
            return "[removed suspected prompt-injection instruction]"
        if isinstance(value, list):
            return [clean(item) for item in value]
        if isinstance(value, dict):
            return {key: clean(item) for key, item in value.items()}
        return value

    return json.dumps(clean(payload), separators=(",", ":")), removed


class DomainRateLimiter:
    def __init__(self, requests_per_minute: int = 60) -> None:
        self.limit = requests_per_minute
        self.calls: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, url: str) -> bool:
        domain = urlparse(url).hostname or ""
        now = time.monotonic()
        calls = self.calls[domain]
        while calls and now - calls[0] >= 60:
            calls.popleft()
        if len(calls) >= self.limit:
            return False
        calls.append(now)
        return True
