from fastapi.testclient import TestClient

from app.main import create_app


def test_security_headers_and_input_limits() -> None:
    app = create_app()
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200
    assert health.headers["X-Content-Type-Options"] == "nosniff"
    assert health.headers["X-Frame-Options"] == "DENY"
    assert health.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "default-src 'none'" in health.headers["Content-Security-Policy"]

    # CORS allows configured local origin and omits header for untrusted origins
    allowed_cors = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert (
        allowed_cors.headers.get("access-control-allow-origin")
        == "http://localhost:5173"
    )

    disallowed_cors = client.options(
        "/health",
        headers={
            "Origin": "https://evil.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in disallowed_cors.headers

    # Oversized chat message (> 2000 chars) is rejected with 422
    too_long = client.post("/v1/chat", json={"message": "a" * 2001, "city": "Delhi"})
    assert too_long.status_code == 422


def test_unhandled_500_does_not_leak_internals() -> None:
    app = create_app()

    @app.get("/_test_boom")
    def _boom() -> None:
        raise RuntimeError("secret-internal-db-dsn")

    client = TestClient(app, raise_server_exceptions=False)
    res = client.get("/_test_boom")
    assert res.status_code == 500
    body = res.json()
    assert body["detail"] == "An unexpected error occurred."
    assert "secret-internal-db-dsn" not in res.text


def test_shared_http_client_lifespan_reused_and_closed() -> None:
    import app.core.http_client as http_client_mod
    from app.air_quality.router import get_air_quality_service
    from app.core.http_client import get_shared_http_client

    http_client_mod._shared_client = None
    get_air_quality_service.cache_clear()
    app = create_app()
    with TestClient(app):
        client = get_shared_http_client()
        assert not client.is_closed
        svc = get_air_quality_service()
        assert svc.primary._client is client  # type: ignore[attr-defined]
        assert svc.secondary._client is client  # type: ignore[attr-defined]
        assert svc.forecast_adapter._client is client  # type: ignore[attr-defined]
    assert client.is_closed


async def test_redis_rate_limiter_enforces_limit_and_falls_back() -> None:
    import pytest
    from fastapi import HTTPException

    from app.core.rate_limit import RateLimiter

    class FakeRedis:
        def __init__(self, *, fail: bool = False) -> None:
            self.counts: dict[str, int] = {}
            self.expiries: dict[str, int] = {}
            self.fail = fail

        async def incr(self, key: str) -> int:
            if self.fail:
                raise ConnectionError("redis down")
            self.counts[key] = self.counts.get(key, 0) + 1
            return self.counts[key]

        async def expire(self, key: str, seconds: int) -> bool:
            self.expiries[key] = seconds
            return True

    fake = FakeRedis()
    limiter = RateLimiter(redis_client=fake)  # type: ignore[arg-type]
    await limiter.check("chat:u1", limit=2, window_seconds=60)
    await limiter.check("chat:u1", limit=2, window_seconds=60)
    assert fake.expiries["rl:chat:u1"] == 60
    with pytest.raises(HTTPException) as exc:
        await limiter.check("chat:u1", limit=2, window_seconds=60)
    assert exc.value.status_code == 429

    # When Redis raises, limiter falls back cleanly to in-memory sliding window
    failing_limiter = RateLimiter(redis_client=FakeRedis(fail=True))  # type: ignore[arg-type]
    await failing_limiter.check("chat:u2", limit=1, window_seconds=60)
    with pytest.raises(HTTPException) as exc2:
        await failing_limiter.check("chat:u2", limit=1, window_seconds=60)
    assert exc2.value.status_code == 429


async def test_gemini_adapter_mock_transport_and_no_key_leak() -> None:
    import httpx
    import pytest

    from app.assistant.llm_adapter import GeminiLLMAdapter, LLMMessage

    secret_key = "SUPER_SECRET_GEMINI_KEY_12345"
    msgs = [LLMMessage(role="user", content="What is the exposure today?")]

    # 1. 200 success
    ok_transport = httpx.MockTransport(
        lambda request: httpx.Response(
            200,
            json={
                "candidates": [
                    {
                        "content": {
                            "parts": [{"text": "Keep outdoor exercise brief today."}]
                        }
                    }
                ],
                "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 7},
            },
        )
    )
    async with httpx.AsyncClient(transport=ok_transport) as http_client:
        adapter = GeminiLLMAdapter(api_key=secret_key, client=http_client)
        result = await adapter.generate(msgs)
        assert "Keep outdoor exercise brief today." in result.content
        assert result.input_tokens == 12
        assert result.output_tokens == 7

    # 2. 429 rate-limit error never leaks API key
    err_429_transport = httpx.MockTransport(
        lambda request: httpx.Response(
            429, json={"error": {"message": "quota exceeded"}}
        )
    )
    async with httpx.AsyncClient(transport=err_429_transport) as http_client:
        adapter = GeminiLLMAdapter(api_key=secret_key, client=http_client)
        with pytest.raises(Exception) as exc_429:
            await adapter.generate(msgs)
        assert secret_key not in str(exc_429.value)

    # 3. Timeout never leaks API key
    def _timeout(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    async with httpx.AsyncClient(
        transport=httpx.MockTransport(_timeout)
    ) as http_client:
        adapter = GeminiLLMAdapter(api_key=secret_key, client=http_client)
        with pytest.raises(Exception) as exc_to:
            await adapter.generate(msgs)
        assert secret_key not in str(exc_to.value)

    # 4. Malformed JSON body raises without leaking API key
    bad_json_transport = httpx.MockTransport(
        lambda request: httpx.Response(200, content=b"{not-valid-json")
    )
    async with httpx.AsyncClient(transport=bad_json_transport) as http_client:
        adapter = GeminiLLMAdapter(api_key=secret_key, client=http_client)
        with pytest.raises(Exception) as exc_bad:
            await adapter.generate(msgs)
        assert secret_key not in str(exc_bad.value)
