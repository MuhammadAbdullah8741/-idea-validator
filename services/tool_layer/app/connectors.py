from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass

import httpx

from .models import SourceSearchRequest, SourceSearchResponse
from .security import DomainRateLimiter, sanitize_untrusted_payload


@dataclass
class RedditToken:
    value: str
    expires_at: float


class SourceConnectors:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client
        self.limiter = DomainRateLimiter(30)
        self.reddit_token: RedditToken | None = None
        self.user_agent = os.getenv(
            "SOURCE_USER_AGENT", "web:fast.idea-validator:0.1 (educational project)"
        )

    async def search_github(self, request: SourceSearchRequest) -> SourceSearchResponse:
        url = "https://api.github.com/search/repositories"
        if not self.limiter.allow(url):
            raise RuntimeError("GitHub connector rate limit exceeded")
        headers = {"Accept": "application/vnd.github+json"}
        token = os.getenv("GITHUB_TOKEN")
        if token:
            headers["Authorization"] = f"Bearer {token}"
        response = await self.client.get(
            url,
            params={
                "q": request.query,
                "sort": "updated",
                "order": "desc",
                "per_page": request.limit,
                "page": request.page,
            },
            headers=headers,
        )
        response.raise_for_status()
        payload = self._sanitized_json(response)
        return SourceSearchResponse(source="github", items=payload.get("items", []))

    async def search_reddit(self, request: SourceSearchRequest) -> SourceSearchResponse:
        token = await self._get_reddit_token()
        url = "https://oauth.reddit.com/search"
        if not self.limiter.allow(url):
            raise RuntimeError("Reddit connector rate limit exceeded")
        response = await self.client.get(
            url,
            params={
                "q": request.query,
                "sort": "new",
                "type": "link",
                "limit": request.limit,
                "restrict_sr": "false",
                "after": request.cursor,
            },
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": self.user_agent,
            },
        )
        response.raise_for_status()
        payload = self._sanitized_json(response)
        children = payload.get("data", {}).get("children", [])
        return SourceSearchResponse(
            source="reddit",
            items=[child.get("data", {}) for child in children],
            next_cursor=payload.get("data", {}).get("after"),
        )

    async def _get_reddit_token(self) -> str:
        if self.reddit_token and self.reddit_token.expires_at > time.monotonic() + 30:
            return self.reddit_token.value
        client_id = os.getenv("REDDIT_CLIENT_ID")
        client_secret = os.getenv("REDDIT_CLIENT_SECRET")
        if not client_id or not client_secret:
            raise RuntimeError("Reddit OAuth credentials are not configured")
        response = await self.client.post(
            "https://www.reddit.com/api/v1/access_token",
            data={"grant_type": "client_credentials"},
            auth=(client_id, client_secret),
            headers={"User-Agent": self.user_agent},
        )
        response.raise_for_status()
        payload = response.json()
        self.reddit_token = RedditToken(
            value=payload["access_token"],
            expires_at=time.monotonic() + int(payload.get("expires_in", 3600)),
        )
        return self.reddit_token.value

    @staticmethod
    def _sanitized_json(response: httpx.Response) -> dict:
        sanitized, _ = sanitize_untrusted_payload(
            response.text, response.headers.get("content-type", "application/json")
        )
        return json.loads(sanitized)
