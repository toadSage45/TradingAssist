"""Effective-dated NSE market rules (sessions, tick bands, intraday costs, algo limits).

Values live in ``config/market_rules.yaml`` (YAML 1.2, parsed with ruamel.yaml) and are
sourced from the Phase 0B verification report. Code must read regulated values only via
``MarketRulesRegistry.for_date``, so backtests use the rules that were in force on each
historical date.
"""

from __future__ import annotations

from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from ruamel.yaml import YAML


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TimeWindow(_Frozen):
    start: time
    end: time

    @model_validator(mode="after")
    def _ordered(self) -> TimeWindow:
        if not self.start < self.end:
            raise ValueError(f"window start {self.start} must be before end {self.end}")
        return self


class Sessions(_Frozen):
    """Exchange session timetable (IST) for normal trading days."""

    pre_open_start: time
    pre_open_market_orders_end: time | None = None
    pre_open_random_close: TimeWindow
    pre_open_matching_end: time
    market_open: time
    cts_end_cas_stocks: time
    cts_end_non_cas_stocks: time
    closing_auction: TimeWindow | None = None
    fno_close: time
    fno_close_expiring_index: time | None = None

    @model_validator(mode="after")
    def _ordered(self) -> Sessions:
        if not (
            self.pre_open_start
            < self.pre_open_random_close.start
            < self.pre_open_random_close.end
            <= self.pre_open_matching_end
            <= self.market_open
        ):
            raise ValueError("pre-open phases must be ordered and end by market_open")
        if self.pre_open_market_orders_end is not None and not (
            self.pre_open_start
            < self.pre_open_market_orders_end
            <= self.pre_open_random_close.start
        ):
            raise ValueError("pre_open_market_orders_end must fall inside the pre-open entry phase")
        if not self.market_open < self.cts_end_cas_stocks <= self.cts_end_non_cas_stocks:
            raise ValueError("continuous-session ends must follow market_open")
        if (
            self.closing_auction is not None
            and self.closing_auction.start != self.cts_end_cas_stocks
        ):
            raise ValueError("closing auction must start when CAS stocks' continuous session ends")
        return self


class TickBand(_Frozen):
    max_price_paise: int | None = Field(default=None, gt=0)
    tick_paise: int = Field(gt=0)


class EquityIntradayFees(_Frozen):
    """Statutory + exchange rates as fractions of turnover (not percent)."""

    stt_sell: Decimal
    exchange_txn: Decimal
    sebi_fee: Decimal
    stamp_buy: Decimal
    gst: Decimal
    exchange_txn_is_approximate: bool = False


class AlgoRules(_Frozen):
    ops_threshold: int = Field(ge=1)
    client_ops_cap: int = Field(ge=1)
    market_orders_allowed: Literal[False]
    static_ip_required: bool

    @model_validator(mode="after")
    def _cap_below_threshold(self) -> AlgoRules:
        if self.client_ops_cap >= self.ops_threshold:
            raise ValueError("client_ops_cap must stay below the exchange ops_threshold")
        return self


class MarketRuleVersion(_Frozen):
    id: str
    effective_from: date
    effective_to: date | None = None
    sources: tuple[str, ...] = ()
    notes: str = ""
    sessions: Sessions
    tick_bands_paise: tuple[TickBand, ...]
    equity_intraday: EquityIntradayFees
    algo: AlgoRules

    @field_validator("tick_bands_paise")
    @classmethod
    def _bands_ascending(cls, bands: tuple[TickBand, ...]) -> tuple[TickBand, ...]:
        if not bands or bands[-1].max_price_paise is not None:
            raise ValueError("last tick band must be open-ended (max_price_paise: null)")
        previous = 0
        for band in bands[:-1]:
            if band.max_price_paise is None or band.max_price_paise <= previous:
                raise ValueError("tick band ceilings must be strictly ascending")
            previous = band.max_price_paise
        return bands

    @model_validator(mode="after")
    def _dates(self) -> MarketRuleVersion:
        if self.effective_to is not None and self.effective_to < self.effective_from:
            raise ValueError(f"{self.id}: effective_to precedes effective_from")
        return self

    def tick_for_price(self, price_paise: int) -> int:
        """Fallback tick from the price bands. The instrument master's tick always wins."""
        for band in self.tick_bands_paise:
            if band.max_price_paise is None or price_paise <= band.max_price_paise:
                return band.tick_paise
        raise RuntimeError("unreachable: last band is open-ended")


class MarketRulesRegistry(_Frozen):
    schema_version: Literal[1]
    versions: tuple[MarketRuleVersion, ...]

    @model_validator(mode="after")
    def _contiguous(self) -> MarketRulesRegistry:
        if not self.versions:
            raise ValueError("at least one rule version is required")
        last = len(self.versions) - 1
        for idx, current in enumerate(self.versions):
            if idx < last and current.effective_to is None:
                raise ValueError(f"{current.id}: only the last version may be open-ended")
            if idx == last and current.effective_to is not None:
                raise ValueError(f"{current.id}: the last version must be open-ended")
            if idx > 0:
                previous = self.versions[idx - 1]
                if previous.effective_to is None:  # already rejected above; keeps mypy happy
                    raise ValueError(f"{previous.id}: only the last version may be open-ended")
                expected = previous.effective_to + timedelta(days=1)
                if current.effective_from < expected:
                    raise ValueError(f"overlap between {previous.id} and {current.id}")
                if current.effective_from > expected:
                    raise ValueError(f"gap between {previous.id} and {current.id}")
        return self

    def for_date(self, trading_date: date) -> MarketRuleVersion:
        for version in self.versions:
            if trading_date >= version.effective_from and (
                version.effective_to is None or trading_date <= version.effective_to
            ):
                return version
        raise KeyError(f"no market rule version covers {trading_date.isoformat()}")


def parse_yaml_text(text: str) -> object:
    """Parse YAML 1.2 safely (unquoted ``15:15`` stays a string, never 915)."""
    yaml = YAML(typ="safe")
    yaml.version = (1, 2)
    return yaml.load(text)


def load_market_rules(path: Path) -> MarketRulesRegistry:
    return MarketRulesRegistry.model_validate(parse_yaml_text(path.read_text(encoding="utf-8")))
