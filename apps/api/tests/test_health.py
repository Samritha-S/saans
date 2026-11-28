from fastapi import HTTPException
from fastapi.testclient import TestClient

from app.main import create_app


def test_health_endpoint_returns_ok_and_request_id() -> None:
    app = create_app()
    client = TestClient(app)

    response = client.get("/health", headers={"X-Request-ID": "test-req-123"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "test-req-123"
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "AirWise API"


def test_http_exception_uses_rfc7807_format() -> None:
    app = create_app()

    @app.get("/boom")
    async def boom() -> None:
        raise HTTPException(status_code=404, detail="Station not found")

    client = TestClient(app)
    response = client.get("/boom")

    assert response.status_code == 404
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["title"] == "HTTP Error"
    assert body["status"] == 404
    assert body["detail"] == "Station not found"
    assert body["instance"] == "/boom"
    assert "request_id" in body


def test_unhandled_exception_uses_rfc7807_format() -> None:
    app = create_app()

    @app.get("/crash")
    async def crash() -> None:
        raise RuntimeError("sensitive internal detail")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/crash")

    assert response.status_code == 500
    assert response.headers["content-type"].startswith("application/problem+json")
    body = response.json()
    assert body["title"] == "Internal Server Error"
    assert body["detail"] == "An unexpected error occurred."
    assert "sensitive internal detail" not in str(body)
