from __future__ import annotations

import os
import time
from dataclasses import dataclass
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx

from .models import FetchRequest, FetchResponse
from .security import DomainRateLimiter, sanitize_untrusted_payload


DEFAULT_DOMAINS = {
    "hacker-news.firebaseio.com",
    "api.github.com",
    "www.reddit.com",
    "oauth.reddit.com",
    "api.producthunt.com",
    "dev.to",
    "api.stackexchange.com",
}

ROBOTS_EXEMPT_DOMAINS = DEFAULT_DOMAINS - {"dev.to", "api.stackexchange.com"}


@dataclass
class CacheEntry:
    expires_at: float
    response: FetchResponse


class ControlledFetcher:
    def __init__(
        self,
        client: httpx.AsyncClient | None = None,
        allowed_domains: set[str] | None = None,
    ) -> None:
        configured = {
            item.strip().lower()
            for item in os.getenv("TOOL_ALLOWED_DOMAINS", "").split(",")
            if item.strip()
        }
        self.allowed_domains = allowed_domains or configured or DEFAULT_DOMAINS
        self.client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(12),
            follow_redirects=False,
            headers={"User-Agent": "FAST-IdeaValidator/0.1 educational-project"},
        )
        self.rate_limiter = DomainRateLimiter(
            int(os.getenv("TOOL_REQUESTS_PER_MINUTE", "60"))
        )
        self.cache: dict[str, CacheEntry] = {}
        self.robots_cache: dict[str, tuple[float, RobotFileParser]] = {}

    def validate_url(self, url: str) -> None:
        parsed = urlparse(url)
        if parsed.scheme != "https":
            raise ValueError("only HTTPS URLs are allowed")
        if not parsed.hostname or parsed.hostname.lower() not in self.allowed_domains:
            raise ValueError("domain is not on the Tool Layer allow-list")
        if parsed.username or parsed.password:
            raise ValueError("credentials in URLs are not allowed")

    async def fetch(self, request: FetchRequest) -> FetchResponse:
        url = str(request.url)
        self.validate_url(url)
        cached = self.cache.get(url)
        if cached and cached.expires_at > time.monotonic():
            return cached.response.model_copy(update={"cached": True})
        if not self.rate_limiter.allow(url):
            raise RuntimeError("domain rate limit exceeded")

        if not await self._robots_allowed(url):
            raise ValueError("robots.txt disallows this fetch")

        async with self.client.stream("GET", url) as response:
            response.raise_for_status()
            chunks: list[bytes] = []
            size = 0
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > request.max_bytes:
                    raise ValueError("response exceeds max_bytes")
                chunks.append(chunk)
            raw = b"".join(chunks)
            encoding = response.encoding or "utf-8"
            text = raw.decode(encoding, errors="replace")
            content_type = response.headers.get("content-type", "")
            sanitized, removed = sanitize_untrusted_payload(text, content_type)
            result = FetchResponse(
                url=str(response.url),
                status_code=response.status_code,
                content_type=content_type,
                text=sanitized,
                cached=False,
                sanitized_lines=removed,
            )
            self.cache[url] = CacheEntry(time.monotonic() + 300, result)
            return result

    async def _robots_allowed(self, url: str) -> bool:
        domain = urlparse(url).hostname or ""
        if domain in ROBOTS_EXEMPT_DOMAINS:
            return True
        cached = self.robots_cache.get(domain)
        if cached and cached[0] > time.monotonic():
            return cached[1].can_fetch("FAST-IdeaValidator", url)
        parser = RobotFileParser()
        parser.set_url(f"https://{domain}/robots.txt")
        try:
            response = await self.client.get(parser.url)
            if response.status_code >= 400:
                parser.parse([])
            else:
                parser.parse(response.text.splitlines())
        except httpx.HTTPError:
            return False
        self.robots_cache[domain] = (time.monotonic() + 3600, parser)
        return parser.can_fetch("FAST-IdeaValidator", url)

    async def close(self) -> None:
        await self.client.aclose()
