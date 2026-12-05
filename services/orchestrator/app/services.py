from __future__ import annotations

import time

import httpx


class ServiceGateway:
    def __init__(
        self,
        analyst_url: str,
        kb_url: str,
        validators_url: str | None = None,
        critic_url: str | None = None,
        client: httpx.AsyncClient | None = None,
        max_retries: int = 2,
    ) -> None:
        self.analyst_url = analyst_url.rstrip("/")
        self.kb_url = kb_url.rstrip("/")
        self.validators_url = validators_url.rstrip("/") if validators_url else None
        self.critic_url = critic_url.rstrip("/") if critic_url else None
        self.client = client or httpx.AsyncClient(timeout=15)
        self.max_retries = max_retries

    async def analyse(self) -> tuple[dict, int, int]:
        return await self._request("POST", f"{self.analyst_url}/analyse-kb?months=6")

    async def search(self, query: str, limit: int) -> tuple[dict, int, int]:
        return await self._request(
            "POST",
            f"{self.kb_url}/search",
            json={"query": query, "limit": limit},
        )

    async def validate(self, payload: dict) -> tuple[dict, int, int]:
        if not self.validators_url:
            raise RuntimeError("Validators service is not configured")
        return await self._request(
            "POST", f"{self.validators_url}/validate", json=payload
        )

    async def check_claims(self, payload: dict) -> tuple[dict, int, int]:
        if not self.critic_url:
            raise RuntimeError("Critic service is not configured")
        return await self._request("POST", f"{self.critic_url}/check", json=payload)

    async def _request(self, method: str, url: str, **kwargs) -> tuple[dict, int, int]:
        started = time.perf_counter()
        retries = 0
        while True:
            try:
                response = await self.client.request(method, url, **kwargs)
                response.raise_for_status()
                latency = int((time.perf_counter() - started) * 1000)
                return response.json(), retries, latency
            except (httpx.TimeoutException, httpx.NetworkError):
                if retries >= self.max_retries:
                    raise
                retries += 1

    async def close(self) -> None:
        await self.client.aclose()
