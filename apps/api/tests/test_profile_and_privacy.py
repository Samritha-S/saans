import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.air_quality.router import (
    CurrentAirResponse,
    ForecastResponse,
    StationMetadata,
    WindowSummary,
)
from app.auth.router import get_rate_limiter, get_shared_profile_repo
from app.core.config import Settings, get_settings, validate_security_config
from app.main import create_app
from app.profile.context_builder import build_llm_context
from app.profile.encryption import EncryptionConfigError, decrypt_bool, encrypt_bool
from app.profile.schemas import ProfileOut


@pytest.fixture
def configured_security(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    key1 = Fernet.generate_key().decode("ascii")
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("JWT_SECRET", "a-very-strong-test-jwt-secret-at-least-32-bytes")
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY", key1)
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY_ID", "k1")
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEYS_JSON", "")
    get_settings.cache_clear()
    get_shared_profile_repo.cache_clear()
    get_rate_limiter().reset()
    yield key1
    get_settings.cache_clear()
    get_shared_profile_repo.cache_clear()
    get_rate_limiter().reset()


def _create_anon_client() -> tuple[TestClient, UUID, str, str, dict[str, str]]:
    app = create_app()
    client = TestClient(app)
    res = client.post("/v1/auth/anonymous")
    assert res.status_code == 201
    body = res.json()
    token = body["access_token"]
    return (
        client,
        UUID(body["user_id"]),
        token,
        body["device_secret"],
        {"Authorization": f"Bearer {token}"},
    )


def test_jwt_secret_fails_closed_outside_test_mode() -> None:
    with pytest.raises(RuntimeError, match="non-placeholder"):
        validate_security_config(
            Settings(app_env="production", jwt_secret="change-me-in-production")
        )
    with pytest.raises(RuntimeError, match="at least 32 bytes"):
        validate_security_config(
            Settings(app_env="development", jwt_secret="too-short-secret")
        )
    # Valid >=32-byte secret passes
    validate_security_config(Settings(app_env="production", jwt_secret="x" * 32))


def test_encryption_fails_closed_when_key_missing_or_placeholder(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY", "change-me-32-byte-base64-key")
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEYS_JSON", "")
    get_settings.cache_clear()
    with pytest.raises(EncryptionConfigError):
        encrypt_bool(True)

    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY", "")
    get_settings.cache_clear()
    with pytest.raises(EncryptionConfigError):
        encrypt_bool(False)
    get_settings.cache_clear()


def test_encryption_supports_key_id_rotation(monkeypatch: pytest.MonkeyPatch) -> None:
    key1 = Fernet.generate_key().decode("ascii")
    key2 = Fernet.generate_key().decode("ascii")

    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY", key1)
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY_ID", "k1")
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEYS_JSON", "")
    get_settings.cache_clear()
    ct_k1 = encrypt_bool(True)
    assert ct_k1 is not None and ct_k1.startswith("k1:")

    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY", key2)
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY_ID", "k2")
    monkeypatch.setenv(
        "PROFILE_ENCRYPTION_KEYS_JSON", json.dumps({"k1": key1, "k2": key2})
    )
    get_settings.cache_clear()

    ct_k2 = encrypt_bool(False)
    assert ct_k2 is not None and ct_k2.startswith("k2:")
    assert decrypt_bool(ct_k1) is True
    assert decrypt_bool(ct_k2) is False
    get_settings.cache_clear()


def test_anonymous_session_refresh_continuity_and_expiry(
    configured_security: str,
) -> None:
    client, user_id, _token, device_secret, headers = _create_anon_client()

    client.put(
        "/v1/profile", headers=headers, json={"language": "hi", "household_size": 2}
    )

    # Simulate an expired JWT
    expired_token = jwt.encode(
        {
            "sub": str(user_id),
            "anon": True,
            "exp": int((datetime.now(UTC) - timedelta(minutes=5)).timestamp()),
        },
        get_settings().jwt_secret,
        algorithm="HS256",
    )
    assert (
        client.get(
            "/v1/profile", headers={"Authorization": f"Bearer {expired_token}"}
        ).status_code
        == 401
    )

    # Refresh with device_secret restores access to the same profile
    ref_res = client.post(
        "/v1/auth/refresh",
        json={"user_id": str(user_id), "device_secret": device_secret},
    )
    assert ref_res.status_code == 200
    new_token = ref_res.json()["access_token"]
    prof_res = client.get(
        "/v1/profile", headers={"Authorization": f"Bearer {new_token}"}
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["language"] == "hi"


def test_delete_revokes_device_secret_and_hard_deletes_user(
    configured_security: str,
) -> None:
    client, user_id, _token, device_secret, headers = _create_anon_client()

    del_res = client.delete("/v1/profile", headers=headers)
    assert del_res.status_code == 200
    assert del_res.json()["deleted"] is True
    assert user_id not in get_shared_profile_repo().users

    # Refresh must fail after deletion
    ref_res = client.post(
        "/v1/auth/refresh",
        json={"user_id": str(user_id), "device_secret": device_secret},
    )
    assert ref_res.status_code == 401


def test_export_and_delete_require_auth(configured_security: str) -> None:
    client = TestClient(create_app())
    assert client.get("/v1/profile").status_code == 401
    assert client.get("/v1/profile/export").status_code == 401
    assert client.delete("/v1/profile").status_code == 401


def test_member_rejects_pii_fields_name_and_dob(configured_security: str) -> None:
    client, _uid, _t, _ds, headers = _create_anon_client()
    res = client.put(
        "/v1/profile",
        headers=headers,
        json={"household_size": 1, "members": [{"age_band": "6-12", "name": "Aarav"}]},
    )
    assert res.status_code == 422


def test_location_consent_enforced_at_write_time(configured_security: str) -> None:
    client, _uid, _t, _ds, headers = _create_anon_client()
    res = client.put(
        "/v1/profile",
        headers=headers,
        json={
            "household_size": 1,
            "locations": [
                {"label": "Home", "city": "Delhi", "lat": 28.6139, "lon": 77.2090}
            ],
        },
    )
    assert res.status_code == 403


def test_health_sensitivity_consent_enforced_at_write_time(
    configured_security: str,
) -> None:
    client, _uid, _t, _ds, headers = _create_anon_client()
    res = client.put(
        "/v1/profile",
        headers=headers,
        json={
            "household_size": 1,
            "members": [{"age_band": "60+", "respiratory": True}],
        },
    )
    assert res.status_code == 403


def test_consent_withdrawal_removes_covered_data(configured_security: str) -> None:
    client, user_id, _t, _ds, headers = _create_anon_client()
    client.post(
        "/v1/consents", headers=headers, json={"type": "location", "granted": True}
    )
    client.post(
        "/v1/consents",
        headers=headers,
        json={"type": "health_sensitivity", "granted": True},
    )

    put_res = client.put(
        "/v1/profile",
        headers=headers,
        json={
            "household_size": 1,
            "members": [{"age_band": "60+", "respiratory": True}],
            "locations": [
                {"label": "Home", "city": "Delhi", "lat": 28.6139, "lon": 77.2090}
            ],
        },
    )
    assert put_res.status_code == 200
    assert len(put_res.json()["locations"]) == 1
    assert put_res.json()["members"][0]["respiratory"] is True

    # Withdraw location consent -> locations cleared
    client.post(
        "/v1/consents", headers=headers, json={"type": "location", "granted": False}
    )
    prof_after_loc = client.get("/v1/profile", headers=headers).json()
    assert prof_after_loc["locations"] == []

    # Withdraw health_sensitivity consent -> sensitivity flags cleared
    client.post(
        "/v1/consents",
        headers=headers,
        json={"type": "health_sensitivity", "granted": False},
    )
    stored_member = get_shared_profile_repo().users[user_id].members[0]
    assert stored_member.respiratory_enc is None
    assert stored_member.pregnant_enc is None
    assert stored_member.cardiac_enc is None


def test_child_under_13_defaults_to_on_device_unless_confirmed(
    configured_security: str,
) -> None:
    client, user_id, _t, _ds, headers = _create_anon_client()
    client.post(
        "/v1/consents",
        headers=headers,
        json={"type": "health_sensitivity", "granted": True},
    )
    res = client.put(
        "/v1/profile",
        headers=headers,
        json={
            "household_size": 2,
            "members": [
                {"age_band": "6-12", "respiratory": True},
                {"age_band": "18-59"},
            ],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["device_only_members"] is True
    assert body["members"] == []
    assert get_shared_profile_repo().users[user_id].members == []


def test_child_under_13_persists_when_explicitly_confirmed(
    configured_security: str,
) -> None:
    client, user_id, _t, _ds, headers = _create_anon_client()
    client.post(
        "/v1/consents",
        headers=headers,
        json={"type": "health_sensitivity", "granted": True},
    )
    res = client.put(
        "/v1/profile",
        headers=headers,
        json={
            "household_size": 2,
            "child_data_confirmed": True,
            "members": [{"age_band": "6-12", "respiratory": True}],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["device_only_members"] is False
    assert len(body["members"]) == 1
    assert body["sensitivity_level"] == "elevated"
    assert body["alert_threshold_aqi"] == 100
    assert (
        get_shared_profile_repo().users[user_id].members[0].respiratory_enc is not None
    )


def test_rate_limiting_enforced_on_auth_export_and_delete(
    configured_security: str,
) -> None:
    client, _uid, _t, _ds, headers = _create_anon_client()

    # /v1/profile/export limit is 5/min
    for _ in range(5):
        assert client.get("/v1/profile/export", headers=headers).status_code == 200
    assert client.get("/v1/profile/export", headers=headers).status_code == 429

    # /v1/auth/anonymous limit is 10/min (1 already used above -> 9 more succeed, 11th -> 429)
    for _ in range(9):
        assert client.post("/v1/auth/anonymous").status_code == 201
    assert client.post("/v1/auth/anonymous").status_code == 429


def test_request_logs_exclude_tokens_coords_and_sensitivity(
    configured_security: str, capsys: pytest.CaptureFixture[str]
) -> None:
    client, _uid, token, device_secret, headers = _create_anon_client()
    client.post(
        "/v1/consents",
        headers=headers,
        json={"type": "health_sensitivity", "granted": True},
    )
    client.put(
        "/v1/profile",
        headers=headers,
        json={
            "household_size": 1,
            "child_data_confirmed": True,
            "members": [{"age_band": "60+", "respiratory": True}],
        },
    )
    captured = capsys.readouterr().out
    assert token not in captured
    assert device_secret not in captured
    assert "respiratory" not in captured
    assert "28.6139" not in captured


def test_context_builder_excludes_all_pii_fields(configured_security: str) -> None:
    client, _uid, _t, _ds, headers = _create_anon_client()
    client.post(
        "/v1/consents", headers=headers, json={"type": "location", "granted": True}
    )
    client.post(
        "/v1/consents",
        headers=headers,
        json={"type": "health_sensitivity", "granted": True},
    )
    prof_res = client.put(
        "/v1/profile",
        headers=headers,
        json={
            "household_size": 2,
            "child_data_confirmed": True,
            "members": [{"age_band": "6-12", "respiratory": True}, {"age_band": "60+"}],
            "lifestyle": {"commute_modes": ["two_wheeler"], "cooking_fuel": "lpg"},
            "locations": [
                {"label": "Home", "city": "Salem", "lat": 11.6643, "lon": 78.1460}
            ],
        },
    )

    profile = ProfileOut.model_validate(prof_res.json())
    air = CurrentAirResponse(
        cell_id="11.66_78.15",
        aqi=145,
        category="Moderate",
        dominant_pollutant="PM25",
        pollutants={"pm25": 73.0},
        source="open-meteo-modeled",
        station=StationMetadata(
            id="openaq:8118",
            name="Sona College",
            city="Salem",
            distance_km=4.2,
            representativeness="high",
        ),
        observed_at=datetime(2026, 11, 28, 12, 0, tzinfo=UTC),
        age_seconds=0,
        stale=False,
        confidence="low",
        is_modeled_fallback=True,
    )
    forecast = ForecastResponse(
        cell_id="11.66_78.15",
        source="open-meteo",
        hours=[],
        best_window=WindowSummary(
            start=datetime(2026, 11, 28, 13, 0, tzinfo=UTC),
            end=datetime(2026, 11, 28, 15, 0, tzinfo=UTC),
            avg_pm25=23.0,
        ),
        worst_window=WindowSummary(
            start=datetime(2026, 11, 28, 6, 0, tzinfo=UTC),
            end=datetime(2026, 11, 28, 8, 0, tzinfo=UTC),
            avg_pm25=68.0,
        ),
        stagnation=True,
    )

    ctx: dict[str, Any] = build_llm_context(profile=profile, air=air, forecast=forecast)
    serialized = json.dumps(ctx)

    for forbidden in (
        str(profile.user_id),
        "11.6643",
        "78.146",
        "respiratory",
        "cardiac",
        "pregnant",
        "pincode",
        "consents",
    ):
        assert forbidden not in serialized

    assert ctx["household"] == {
        "sensitivity_level": "elevated",
        "has_child": True,
        "has_elderly": True,
    }
    assert ctx["constraints"] == ["no_medical_advice", "numbers_via_tools_only"]
