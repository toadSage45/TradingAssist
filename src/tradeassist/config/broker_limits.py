"""Typed loader for ``config/broker_limits.yaml`` (Phase 0.17)."""

from __future__ import annotations

from datetime import date, time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from tradeassist.config.market_rules import parse_yaml_text

ENGINE_OPS_CAP = 8  # client-side cap; never above any broker's limit (see effective_ops)


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class StaticIpRules(_Frozen):
    ipv4: bool
    ipv6: bool
    cloud_ok: bool
    change_cooldown_days: int | None = None
    ip_change_invalidates_tokens: bool = False


class MisSquareOff(_Frozen):
    cas: time
    non_cas: time
    fee_paise: int = Field(ge=0)


class BrokerLimits(_Frozen):
    orders_per_second: int = Field(gt=0)
    orders_per_minute: int | None = None
    orders_per_day: int | None = None
    orders_per_30_minutes: int | None = None
    modifications_per_hour: int | None = None
    max_modifications_per_order: int | None = None
    minute_breaches_before_day_block: int | None = None
    market_orders_via_api: Literal["protection_required", "converted_to_mpp", "banned"]
    login_automation_allowed: bool
    token_expiry: str
    kill_switch_api: bool
    static_ip: StaticIpRules
    mis_square_off: MisSquareOff
    mis_cutoffs_confirmed_for_cas_v2: bool

    @property
    def effective_ops(self) -> int:
        """Orders/second the engine may send: below both the broker and our own cap."""
        return min(ENGINE_OPS_CAP, self.orders_per_second - 1)


class BrokerLimitsFile(_Frozen):
    schema_version: Literal[1]
    verified_on: date
    brokers: dict[str, BrokerLimits]


def load_broker_limits(path: Path) -> BrokerLimitsFile:
    return BrokerLimitsFile.model_validate(parse_yaml_text(path.read_text(encoding="utf-8")))
