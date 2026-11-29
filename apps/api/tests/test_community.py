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

    # Create group (1 member -> aggregates hidden below 5)
    created = client.post(
        "/v1/community/groups",
        headers=headers_a,
        json={"label": "Mayur Vihar Block B", "city": "Delhi"},
    )
    assert created.status_code == 201
    data = created.json()
    code = data["invite_code"]
    assert len(code) == 8
    assert data["member_count"] == 1
    assert data["aggregates_hidden"] is True
    assert data["following_plan_count"] is None
    assert data["challenge_participants"] is None
    # Aggregate-only: no names, photos, or member IDs exposed
    assert "members" not in data
    assert "names" not in data

    # Non-member C cannot read group without joining
    assert (
        client.get(f"/v1/community/groups/{code}", headers=headers_c).status_code == 403
    )

    # Users B, C, D join (4 members -> still hidden)
    for h in (headers_b, headers_c, _auth_headers(client)):
        j = client.post(
            "/v1/community/groups/join",
            headers=h,
            json={"invite_code": code.lower()},
        )
        assert j.status_code == 200
        assert j.json()["aggregates_hidden"] is True

    # 5th member joins -> aggregates become visible
    headers_e = _auth_headers(client)
    joined5 = client.post(
        "/v1/community/groups/join",
        headers=headers_e,
        json={"invite_code": code.lower()},
    )
    assert joined5.status_code == 200
    assert joined5.json()["member_count"] == 5
    assert joined5.json()["aggregates_hidden"] is False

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

    # Deleting User B's profile drops count to 4 -> aggregates hidden again
    assert client.delete("/v1/profile", headers=headers_b).status_code == 200
    after_del = client.get(f"/v1/community/groups/{code}", headers=headers_a)
    assert after_del.status_code == 200
    assert after_del.json()["member_count"] == 4
    assert after_del.json()["aggregates_hidden"] is True
    assert after_del.json()["following_plan_count"] is None
    assert after_del.json()["challenge_participants"] is None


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


def test_community_join_brute_force_rate_limited_and_non_member_forbidden() -> None:
    from app.auth.router import get_rate_limiter

    get_community_store().reset()
    get_rate_limiter().reset()
    app = create_app()
    client = TestClient(app)

    owner_headers = _auth_headers(client)
    outsider_headers = _auth_headers(client)
    created = client.post(
        "/v1/community/groups",
        headers=owner_headers,
        json={"label": "Lajpat Nagar II", "city": "Delhi"},
    )
    assert created.status_code == 201
    code = created.json()["invite_code"]

    # Non-member cannot toggle plan or challenge on a group they haven't joined
    assert (
        client.post(
            f"/v1/community/groups/{code}/plan",
            headers=outsider_headers,
            json={"opted_in": True},
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/v1/community/groups/{code}/challenge",
            headers=outsider_headers,
            json={"opted_in": True},
        ).status_code
        == 403
    )

    # Brute-force guessing invite codes is capped at 10 attempts per minute
    for i in range(10):
        res = client.post(
            "/v1/community/groups/join",
            headers=outsider_headers,
            json={"invite_code": f"BADCODE{i}"},
        )
        assert res.status_code == 404

    blocked = client.post(
        "/v1/community/groups/join",
        headers=outsider_headers,
        json={"invite_code": "BADCODE99"},
    )
    assert blocked.status_code == 429
