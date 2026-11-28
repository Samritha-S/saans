from fastapi.testclient import TestClient

from app.main import create_app
from app.planner.router import get_shared_plan_repo


def test_get_today_plan_and_update_action_status() -> None:
    get_shared_plan_repo.cache_clear()
    app = create_app()
    client = TestClient(app)

    res = client.get("/v1/plan/today?city=Delhi&sensitivity_level=elevated&has_child=true")
    assert res.status_code == 200
    body = res.json()
    assert body["city"] == "Delhi"
    assert 1 <= len(body["actions"]) <= 8
    first_action = body["actions"][0]
    assert first_action["status"] == "pending"
    assert first_action["why_calc_id"] is not None

    # Mark done
    upd = client.post(
        f"/v1/plan/actions/{first_action['id']}",
        json={"status": "done"},
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "done"

    # Subsequent GET /v1/plan/today reflects updated status
    res2 = client.get("/v1/plan/today?city=Delhi&sensitivity_level=elevated&has_child=true")
    assert res2.status_code == 200
    assert res2.json()["actions"][0]["status"] == "done"
