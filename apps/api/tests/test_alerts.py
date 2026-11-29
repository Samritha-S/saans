from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from app.alerts.service import (
    AlertScheduler,
    InMemoryAlertStore,
    derive_threshold_aqi,
    get_alert_store,
)
from app.main import create_app
from app.profile.service import derive_alert_threshold


def test_alerts_and_profile_agree_on_thresholds() -> None:
    assert derive_threshold_aqi("elevated") == derive_alert_threshold("elevated") == 100
    assert derive_threshold_aqi("general") == derive_alert_threshold("general") == 200
    assert derive_threshold_aqi("general", custom_threshold_aqi=180) == 180

    store = InMemoryAlertStore()
    scheduler = AlertScheduler(store)
    day_time = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)

    store.subscribe(
        user_id="u_sens",
        endpoint="https://push.example/sens",
        p256dh="k1",
        auth="a1",
        city="Delhi",
        sensitivity_level="elevated",
    )
    store.subscribe(
        user_id="u_gen",
        endpoint="https://push.example/gen",
        p256dh="k2",
        auth="a2",
        city="Delhi",
        sensitivity_level="general",
    )

    # AQI 120 triggers elevated (100) but not general (200)
    sent_sens = scheduler.evaluate_threshold_alert(
        user_id="u_sens", city="Delhi", aqi=120, category="Moderate", now=day_time
    )
    sent_gen = scheduler.evaluate_threshold_alert(
        user_id="u_gen", city="Delhi", aqi=120, category="Moderate", now=day_time
    )
    assert len(sent_sens) == 1
    assert len(sent_gen) == 0
    assert "unsafe" not in sent_sens[0].body.lower()


def test_dedupe_suppresses_duplicate_alerts_within_window() -> None:
    store = InMemoryAlertStore()
    scheduler = AlertScheduler(store)
    t0 = datetime(2026, 11, 28, 10, 0, tzinfo=UTC)

    store.subscribe(
        user_id="u1",
        endpoint="https://push.example/u1",
        p256dh="k",
        auth="a",
        city="Delhi",
        sensitivity_level="sensitive",
    )

    first = scheduler.evaluate_threshold_alert(
        user_id="u1", city="Delhi", aqi=220, category="Poor", now=t0
    )
    second = scheduler.evaluate_threshold_alert(
        user_id="u1",
        city="Delhi",
        aqi=230,
        category="Poor",
        now=t0 + timedelta(minutes=30),
    )
    after_window = scheduler.evaluate_threshold_alert(
        user_id="u1",
        city="Delhi",
        aqi=240,
        category="Poor",
        now=t0 + timedelta(minutes=185),
    )
    assert len(first) == 1
    assert len(second) == 0
    assert len(after_window) == 1


def test_max_three_alerts_per_day_cap() -> None:
    store = InMemoryAlertStore()
    scheduler = AlertScheduler(store)
    t0 = datetime(2026, 11, 28, 8, 0, tzinfo=UTC)

    store.subscribe(
        user_id="u_cap",
        endpoint="https://push.example/cap",
        p256dh="k",
        auth="a",
        city="Delhi",
        sensitivity_level="sensitive",
    )

    for i in range(4):
        scheduler.evaluate_threshold_alert(
            user_id="u_cap",
            city="Delhi",
            aqi=250,
            category="Poor",
            now=t0 + timedelta(hours=4 * i),
        )

    assert len([m for m in store.history if m.user_id == "u_cap"]) == 3


def test_quiet_hours_suppress_threshold_alerts() -> None:
    store = InMemoryAlertStore()
    scheduler = AlertScheduler(store)
    store.subscribe(
        user_id="u_quiet",
        endpoint="https://push.example/q",
        p256dh="k",
        auth="a",
        city="Delhi",
        sensitivity_level="elevated",
    )

    night = datetime(2026, 11, 28, 23, 30, tzinfo=UTC)
    early = datetime(2026, 11, 29, 5, 30, tzinfo=UTC)
    morning = datetime(2026, 11, 29, 6, 15, tzinfo=UTC)

    assert (
        scheduler.evaluate_threshold_alert(
            user_id="u_quiet", city="Delhi", aqi=320, category="Very Poor", now=night
        )
        == []
    )
    assert (
        scheduler.evaluate_threshold_alert(
            user_id="u_quiet", city="Delhi", aqi=320, category="Very Poor", now=early
        )
        == []
    )
    assert (
        len(
            scheduler.evaluate_threshold_alert(
                user_id="u_quiet",
                city="Delhi",
                aqi=320,
                category="Very Poor",
                now=morning,
            )
        )
        == 1
    )


def test_instant_unsubscribe_and_morning_briefing_endpoints() -> None:
    get_alert_store().reset()
    app = create_app()
    client = TestClient(app)

    # Unauthenticated request is rejected
    assert client.get("/v1/alerts/history").status_code == 401

    auth_a = client.post("/v1/auth/anonymous").json()
    auth_b = client.post("/v1/auth/anonymous").json()
    uid_a = auth_a["user_id"]
    headers_a = {"Authorization": f"Bearer {auth_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {auth_b['access_token']}"}

    sub_res = client.post(
        "/v1/alerts/push/subscribe",
        headers=headers_a,
        json={
            "user_id": uid_a,
            "endpoint": "https://push.example/api1",
            "city": "Delhi",
            "sensitivity_level": "sensitive",
        },
    )
    assert sub_res.status_code == 200
    assert sub_res.json()["subscribed"] is True

    # User B cannot subscribe/read/unsubscribe on behalf of User A
    assert (
        client.get(f"/v1/alerts/history?user_id={uid_a}", headers=headers_b).status_code
        == 403
    )
    assert (
        client.post(
            "/v1/alerts/push/unsubscribe",
            headers=headers_b,
            json={"user_id": uid_a, "endpoint": "https://push.example/api1"},
        ).status_code
        == 403
    )

    brief_res = client.post(
        "/v1/alerts/briefing",
        headers=headers_a,
        json={
            "user_id": uid_a,
            "city": "Delhi",
            "aqi": 310,
            "category": "Very Poor",
            "top_action": "Keep windows shut during morning rush.",
            "now": "2026-11-28T08:00:00Z",
        },
    )
    assert brief_res.status_code == 200
    assert brief_res.json()["sent_count"] == 1
    assert "Good morning. Delhi AQI is 310" in brief_res.json()["alerts"][0]["body"]

    # Instant unsubscribe stops further alerts immediately
    unsub_res = client.post(
        "/v1/alerts/push/unsubscribe",
        headers=headers_a,
        json={"user_id": uid_a, "endpoint": "https://push.example/api1"},
    )
    assert unsub_res.json()["unsubscribed"] is True

    eval_after = client.post(
        "/v1/alerts/evaluate",
        headers=headers_a,
        json={
            "user_id": uid_a,
            "city": "Delhi",
            "aqi": 400,
            "category": "Severe",
            "now": "2026-11-28T14:00:00Z",
        },
    )
    assert eval_after.json()["sent_count"] == 0
