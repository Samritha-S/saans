from fastapi.testclient import TestClient

from app.main import create_app
from app.planner.router import get_shared_plan_repo


def _anon_headers(client: TestClient) -> dict[str, str]:
    auth = client.post("/v1/auth/anonymous")
    assert auth.status_code in (200, 201)
    return {"Authorization": f"Bearer {auth.json()['access_token']}"}


def test_get_today_plan_and_update_action_status() -> None:
    get_shared_plan_repo.cache_clear()
    app = create_app()
    client = TestClient(app)

    # Unauthenticated request is rejected
    unauth = client.get("/v1/plan/today?city=Delhi")
    assert unauth.status_code == 401

    headers_a = _anon_headers(client)
    headers_b = _anon_headers(client)

    res = client.get(
        "/v1/plan/today?city=Delhi&sensitivity_level=elevated&has_child=true",
        headers=headers_a,
    )
    assert res.status_code == 200
    body = res.json()
    assert body["city"] == "Delhi"
    assert 1 <= len(body["actions"]) <= 8
    first_action = body["actions"][0]
    assert first_action["status"] == "pending"
    assert first_action["why_calc_id"] is not None

    # User B cannot mutate User A's plan action
    forbidden = client.post(
        f"/v1/plan/actions/{first_action['id']}",
        json={"status": "done"},
        headers=headers_b,
    )
    assert forbidden.status_code == 403

    # User A marks done
    upd = client.post(
        f"/v1/plan/actions/{first_action['id']}",
        json={"status": "done"},
        headers=headers_a,
    )
    assert upd.status_code == 200
    assert upd.json()["status"] == "done"

    # Subsequent GET /v1/plan/today reflects updated status for User A
    res2 = client.get(
        "/v1/plan/today?city=Delhi&sensitivity_level=elevated&has_child=true",
        headers=headers_a,
    )
    assert res2.status_code == 200
    assert res2.json()["actions"][0]["status"] == "done"
