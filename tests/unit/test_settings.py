from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from tradeassist.config.settings import (
    LIVE_ARMING_PHRASE,
    AppSettings,
    Environment,
    LiveTradingNotAllowedError,
    load_settings,
    require_live_trading,
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    import os

    for key in list(os.environ):
        if key.startswith("TRADEASSIST_"):
            monkeypatch.delenv(key)


def test_defaults_are_safe() -> None:
    settings = AppSettings()
    assert settings.env is Environment.DEV
    assert not settings.live_orders_enabled
    with pytest.raises(LiveTradingNotAllowedError):
        require_live_trading(settings)


def test_prod_requires_core_settings() -> None:
    with pytest.raises(ValidationError, match="prod requires"):
        AppSettings(env=Environment.PROD)


def test_wrong_arming_phrase_rejected() -> None:
    with pytest.raises(ValidationError, match="arming phrase"):
        AppSettings(live_trading_armed="yes")


def test_armed_prod_allows_live(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TRADEASSIST_ENV", "prod")
    monkeypatch.setenv("TRADEASSIST_LIVE_TRADING_ARMED", LIVE_ARMING_PHRASE)
    monkeypatch.setenv("TRADEASSIST_WHITELISTED_PRIMARY_IP", "203.0.113.10")
    monkeypatch.setenv("TRADEASSIST_POSTGRES_DSN", "postgresql://x")
    monkeypatch.setenv("TRADEASSIST_VALKEY_DSN", "redis://x")
    settings = AppSettings()
    require_live_trading(settings)
    assert settings.live_orders_enabled


def test_secrets_dir_files_are_read(tmp_path: Path) -> None:
    # Secret files follow the env-var naming: TRADEASSIST_<FIELD>.
    (tmp_path / "TRADEASSIST_TELEGRAM_BOT_TOKEN").write_text("abc:123")
    settings = load_settings(secrets_dir=tmp_path)
    assert settings.telegram_bot_token is not None
    assert settings.telegram_bot_token.get_secret_value() == "abc:123"
    assert "abc:123" not in repr(settings)


def test_unknown_setting_rejected() -> None:
    with pytest.raises(ValidationError):
        AppSettings(not_a_setting=1)  # type: ignore[call-arg]
