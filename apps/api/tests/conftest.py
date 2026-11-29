"""Shared pytest defaults so tests run cleanly without a local .env file."""

import pytest

from app.core.config import get_settings


@pytest.fixture(autouse=True)
def _default_test_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "test")
    get_settings.cache_clear()
