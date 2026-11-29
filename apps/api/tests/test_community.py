from fastapi.testclient import TestClient

from app.community.router import get_community_store
from app.main import create_app


def _auth_headers(client: TestClient) -> dict[str, str]:
    res = client.post("/v1/auth/anonymous")
    assert res.status_code == 201
    return {"Authorization": f"Bearer {res.json()['access_token']}"}


def test_community_group_create_join_aggregates_challenge_and_privacy() -> None:
    get_community_store().reset()
    app = create_app()
    client = TestClient(app)

    headers_a = _auth_headers(client)
    headers_b = _auth_headers(client)
    headers_c = _auth_headers(client)

    # Create group
    created = client.post(
        "/v1/community/groups",
        headers=headers_a,
        json={"label": "Mayur Vihar Block B", "city": "Delhi"},
    )
    assert created.status_code == 201
    data = created.json()
    code = data["invite_code"]
    assert data["member_count"] == 1
    assert data["following_plan_count"] == 0
    assert data["challenge_participants"] == 0
    # Aggregate-only: no names, photos, or member IDs exposed
    assert "members" not in data
    assert "names" not in data

    # Non-member C cannot read group without joining
    assert client.get(f"/v1/community/groups/{code}", headers=headers_c).status_code == 403

    # User B joins with invite code and opts into plan + No-burn week challenge
    joined = client.post(
        "/v1/community/groups/join",
        headers=headers_b,
        json={"invite_code": code.lower()},
    )
    assert joined.status_code == 200
    assert joined.json()["member_count"] == 2

    plan_opt = client.post(
        f"/v1/community/groups/{code}/plan",
        headers=headers_b,
        json={"opted_in": True},
    )
    assert plan_opt.status_code == 200
    assert plan_opt.json()["following_plan_count"] == 1

    chal_opt = client.post(
        f"/v1/community/groups/{code}/challenge",
        headers=headers_b,
        json={"opted_in": True},
    )
    assert chal_opt.status_code == 200
    assert chal_opt.json()["challenge_participants"] == 1

    # Deleting User B's profile removes them from community aggregates
    assert client.delete("/v1/profile", headers=headers_b).status_code == 200
    after_del = client.get(f"/v1/community/groups/{code}", headers=headers_a)
    assert after_del.status_code == 200
    assert after_del.json()["member_count"] == 1
    assert after_del.json()["following_plan_count"] == 0
    assert after_del.json()["challenge_participants"] == 0


def test_community_create_rate_limited() -> None:
    get_community_store().reset()
    app = create_app()
    client = TestClient(app)
    headers = _auth_headers(client)

    for i in range(5):
        r = client.post(
            "/v1/community/groups",
            headers=headers,
            json={"label": f"Block {i}", "city": "Delhi"},
        )
        assert r.status_code == 201
    limited = client.post(
        "/v1/community/groups",
        headers=headers,
        json={"label": "Block 6", "city": "Delhi"},
    )
    assert limited.status_code == 429
