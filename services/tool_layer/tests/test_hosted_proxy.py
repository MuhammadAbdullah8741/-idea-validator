import httpx
import pytest

from app import main


@pytest.mark.anyio
async def test_hosted_proxy_requires_token_and_uses_fixed_gemini_host(monkeypatch) -> None:
    monkeypatch.setenv("HOSTED_FALLBACK_TOKEN", "shared-test-token")
    monkeypatch.setenv("GEMINI_API_KEY", "private-test-key")
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": "{}"}]}}]})

    upstream = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    monkeypatch.setattr(main.fetcher, "client", upstream)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=main.app), base_url="http://tool-layer"
    ) as client:
        payload = {"contents": [{"role": "user", "parts": [{"text": "score"}]}]}
        denied = await client.post("/hosted/gemini/generate", json=payload)
        assert denied.status_code == 401
        allowed = await client.post(
            "/hosted/gemini/generate", json=payload,
            headers={"x-hosted-fallback-token": "shared-test-token"},
        )
        assert allowed.status_code == 200
        assert "private-test-key" not in allowed.text
    assert len(calls) == 1
    assert calls[0].url.host == "generativelanguage.googleapis.com"
    assert calls[0].headers["x-goog-api-key"] == "private-test-key"
    await upstream.aclose()
