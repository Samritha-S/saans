from fastapi.testclient import TestClient

from app.alerts.service import get_alert_store
from app.main import create_app


def test_demo_reset_clears_state_and_reseeds_delhi_child_and_elderly_household() -> None:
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

    res = client.post("/v1/demo/reset")
    assert res.status_code == 200
    body = res.json()
    assert body["reset"] is True
    assert body["city"] == "Delhi"
    assert body["sensitivity_level"] == "elevated"
    assert body["alert_threshold_aqi"] == 100
    assert body["members_count"] == 2
    assert get_alert_store().get_active_subscriptions("temp_user") == []
    assert len(get_alert_store().get_active_subscriptions(body["user_id"])) == 1
