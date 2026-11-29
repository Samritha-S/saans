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
    from app.air_quality.router import get_air_quality_service
    from app.core.http_client import get_shared_http_client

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
