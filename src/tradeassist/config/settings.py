"""Application settings (Phase 0.2).

Precedence: init kwargs (tests) → environment (``TRADEASSIST_*``) → secret files in the
tmpfs directory written by the sops/age pre-start step → defaults. Missing or invalid
settings fail at startup.
"""

from __future__ import annotations

from enum import StrEnum
from ipaddress import IPv4Address
from pathlib import Path
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LIVE_ARMING_PHRASE = "YES_LIVE_MONEY"
DEFAULT_SECRETS_DIR = Path("/run/tradeassist-secrets")


class Environment(StrEnum):
    DEV = "dev"
    PAPER = "paper"
    PROD = "prod"


class LiveTradingNotAllowedError(RuntimeError):
    """Raised when something tries to construct a live broker adapter outside armed prod."""


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="TRADEASSIST_",
        env_nested_delimiter="__",
        extra="forbid",
        frozen=True,
        secrets_dir=None,
    )

    env: Environment = Environment.DEV
    live_trading_armed: str = ""

    whitelisted_primary_ip: IPv4Address | None = None
    whitelisted_secondary_ip: IPv4Address | None = None

    config_dir: Path = Path("config")
    halt_sentinel_path: Path = Path("/var/lib/tradeassist/TRADING_HALTED")
    health_host: str = "127.0.0.1"  # the container sets its bind address via env
    health_port: int = 8080

    postgres_dsn: SecretStr | None = None
    valkey_dsn: SecretStr | None = None
    telegram_bot_token: SecretStr | None = None
    telegram_chat_id: str | None = None
    sentry_dsn: SecretStr | None = None
    collector_healthcheck_url: SecretStr | None = None  # Healthchecks.io ping URL (free)
    groq_api_key: SecretStr | None = None  # free tier
    gemini_api_key: SecretStr | None = None  # free tier (public filings only)
    upstox_analytics_token: SecretStr | None = None  # read-only, 1-year validity
    research_postgres_dsn: SecretStr | None = None  # research node (pgvector)
    data_dir: Path = Path("data")  # research node: pdfs/, snapshots/
    broker_name: Literal["upstox", "angel_one", "shoonya", "dhan", "fyers", "zerodha", "paper"] = (
        "paper"
    )

    @model_validator(mode="after")
    def _prod_requirements(self) -> AppSettings:
        if self.env is Environment.PROD:
            missing = [
                name
                for name in ("whitelisted_primary_ip", "postgres_dsn", "valkey_dsn")
                if getattr(self, name) is None
            ]
            if missing:
                raise ValueError(f"prod requires: {', '.join(missing)}")
        if self.live_trading_armed and self.live_trading_armed != LIVE_ARMING_PHRASE:
            raise ValueError("live_trading_armed must be empty or the exact arming phrase")
        return self

    @property
    def live_orders_enabled(self) -> bool:
        return self.env is Environment.PROD and self.live_trading_armed == LIVE_ARMING_PHRASE


def require_live_trading(settings: AppSettings) -> None:
    """Guard called by every live broker adapter constructor."""
    if not settings.live_orders_enabled:
        raise LiveTradingNotAllowedError(
            f"live orders need env=prod and live_trading_armed={LIVE_ARMING_PHRASE!r} "
            f"(got env={settings.env.value})"
        )


def load_settings(secrets_dir: Path | None = DEFAULT_SECRETS_DIR) -> AppSettings:
    """Load settings, reading secret files from ``secrets_dir`` when it exists."""
    if secrets_dir is not None and secrets_dir.is_dir():
        return AppSettings(_secrets_dir=secrets_dir)
    return AppSettings()
