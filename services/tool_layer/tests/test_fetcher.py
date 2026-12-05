import httpx
import pytest

from app.fetcher import ControlledFetcher
from app.models import FetchRequest


@pytest.mark.anyio
async def test_fetcher_enforces_allowlist_and_caches() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            return httpx.Response(200, text="User-agent: *\nAllow: /", request=request)
        return httpx.Response(
            200,
            text='{"title":"Useful idea"}',
            headers={"content-type": "application/json"},
            request=request,
        )

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    fetcher = ControlledFetcher(client=client, allowed_domains={"allowed.test"})
    first = await fetcher.fetch(FetchRequest(url="https://allowed.test/item"))
    second = await fetcher.fetch(FetchRequest(url="https://allowed.test/item"))
    assert first.cached is False
    assert second.cached is True
    with pytest.raises(ValueError, match="allow-list"):
        await fetcher.fetch(FetchRequest(url="https://blocked.test/item"))
    await fetcher.close()
