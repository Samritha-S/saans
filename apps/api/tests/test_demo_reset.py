import pytest
from fastapi.testclient import TestClient

from app.alerts.service import get_alert_store
from app.core.config import get_settings
from app.main import create_app


def test_demo_reset_clears_state_and_reseeds_delhi_child_and_elderly_household() -> (
    None
):
    app = create_app()
    client = TestClient(app)

    # Seed extra in-memory alert before reset
    get_alert_store().subscribe(
        user_id="temp_user",
        endpoint="https://push.example/temp",
        p256dh="k",
        auth="a",
        city="Salem",
    )
    assert len(get_alert_store().get_active_subscriptions("temp_user")) == 1

    res = client.post(
        "/v1/demo/reset", headers={"X-Demo-Reset-Secret": "dev-demo-reset"}
    )
    assert res.status_code == 200
    body = res.json()
    assert body["reset"] is True
    assert body["city"] == "Delhi"
    assert body["sensitivity_level"] == "elevated"
    assert body["alert_threshold_aqi"] == 100
    assert body["members_count"] == 2
    assert get_alert_store().get_active_subscriptions("temp_user") == []
    assert len(get_alert_store().get_active_subscriptions(body["user_id"])) == 1


def test_demo_reset_requires_secret_and_demo_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = create_app()
    client = TestClient(app)

    missing = client.post("/v1/demo/reset")
    assert missing.status_code == 403

    wrong = client.post(
        "/v1/demo/reset", headers={"X-Demo-Reset-Secret": "wrong-secret"}
    )
    assert wrong.status_code == 403

    monkeypatch.setenv("LLM_API_KEY", "test-live-key")
    get_settings.cache_clear()
    try:
        live_mode = client.post(
            "/v1/demo/reset", headers={"X-Demo-Reset-Secret": "dev-demo-reset"}
        )
        assert live_mode.status_code == 403
    finally:
        monkeypatch.delenv("LLM_API_KEY", raising=False)
        get_settings.cache_clear()

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("JWT_SECRET", "a" * 32)
    get_settings.cache_clear()
    try:
        prod_mode = client.post(
            "/v1/demo/reset", headers={"X-Demo-Reset-Secret": "dev-demo-reset"}
        )
        assert prod_mode.status_code == 403
    finally:
        monkeypatch.delenv("APP_ENV", raising=False)
        monkeypatch.delenv("JWT_SECRET", raising=False)
        get_settings.cache_clear()
