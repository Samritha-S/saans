"""Shared pytest defaults so tests run cleanly without a local .env file."""

import pytest
from cryptography.fernet import Fernet

from app.core.config import get_settings

_TEST_FERNET_KEY = Fernet.generate_key().decode("ascii")
_TEST_JWT_SECRET = "test-only-jwt-secret-key-at-least-32-bytes"


@pytest.fixture(autouse=True)
def _default_test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("JWT_SECRET", _TEST_JWT_SECRET)
    monkeypatch.setenv("PROFILE_ENCRYPTION_KEY", _TEST_FERNET_KEY)
    monkeypatch.setenv("LLM_API_KEY", "")
    monkeypatch.setenv("OPENAQ_API_KEY", "")
    monkeypatch.setenv("WAQI_API_TOKEN", "")
    get_settings.cache_clear()
