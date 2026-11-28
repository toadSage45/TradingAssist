from __future__ import annotations

from datetime import date, time
from typing import Any

import pytest
from pydantic import ValidationError

from tradeassist.config.market_rules import (
    MarketRulesRegistry,
    MarketRuleVersion,
    parse_yaml_text,
)


def test_regimes_by_date(market_rules: MarketRulesRegistry) -> None:
    pre_cas = market_rules.for_date(date(2025, 6, 2))
    cas_v1 = market_rules.for_date(date(2026, 10, 1))
    cas_v2 = market_rules.for_date(date(2026, 12, 7))
    assert pre_cas.sessions.cts_end_cas_stocks == time(15, 30)
    assert pre_cas.sessions.closing_auction is None
    assert cas_v1.sessions.cts_end_cas_stocks == time(15, 15)
    assert cas_v1.sessions.fno_close == time(15, 40)
    assert cas_v1.sessions.pre_open_random_close.start == time(9, 8)
    assert cas_v2.sessions.cts_end_cas_stocks == time(15, 30)
    assert cas_v2.sessions.fno_close == time(15, 45)
    assert cas_v2.sessions.fno_close_expiring_index == time(15, 30)


def test_static_ip_from_april_2026(market_rules: MarketRulesRegistry) -> None:
    assert not market_rules.for_date(date(2026, 3, 31)).algo.static_ip_required
    assert market_rules.for_date(date(2026, 4, 1)).algo.static_ip_required


def test_market_orders_never_allowed(market_rules: MarketRulesRegistry) -> None:
    assert all(v.algo.market_orders_allowed is False for v in market_rules.versions)


@pytest.mark.parametrize(
    ("price_paise", "tick"),
    [(24_999, 1), (25_000, 5), (100_000, 5), (100_005, 10), (500_000, 10), (2_000_100, 500)],
)
def test_tick_bands_2026(market_rules: MarketRulesRegistry, price_paise: int, tick: int) -> None:
    assert market_rules.for_date(date(2026, 11, 27)).tick_for_price(price_paise) == tick


def test_flat_tick_before_april_2025(market_rules: MarketRulesRegistry) -> None:
    assert market_rules.for_date(date(2025, 1, 2)).tick_for_price(24_000) == 5


def test_before_first_version_raises(market_rules: MarketRulesRegistry) -> None:
    with pytest.raises(KeyError):
        market_rules.for_date(date(2023, 12, 31))


def test_yaml_12_keeps_unquoted_times_as_strings() -> None:
    assert parse_yaml_text("t: 15:15") == {"t": "15:15"}


def _version_dict(market_rules: MarketRulesRegistry, **overrides: Any) -> dict[str, Any]:
    data = market_rules.versions[-1].model_dump(mode="json")
    data.update(overrides)
    return data


def test_registry_rejects_gaps_and_overlaps(market_rules: MarketRulesRegistry) -> None:
    a = _version_dict(market_rules, id="a", effective_from="2026-01-01", effective_to="2026-01-31")
    gap = _version_dict(market_rules, id="b", effective_from="2026-02-02", effective_to=None)
    overlap = _version_dict(market_rules, id="b", effective_from="2026-01-31", effective_to=None)
    with pytest.raises(ValidationError, match="gap"):
        MarketRulesRegistry.model_validate({"schema_version": 1, "versions": [a, gap]})
    with pytest.raises(ValidationError, match="overlap"):
        MarketRulesRegistry.model_validate({"schema_version": 1, "versions": [a, overlap]})


def test_registry_requires_open_ended_last(market_rules: MarketRulesRegistry) -> None:
    closed = _version_dict(market_rules, effective_to="2027-01-01")
    with pytest.raises(ValidationError, match="open-ended"):
        MarketRulesRegistry.model_validate({"schema_version": 1, "versions": [closed]})


def test_ops_cap_must_stay_below_threshold(market_rules: MarketRulesRegistry) -> None:
    data = _version_dict(market_rules)
    data["algo"]["client_ops_cap"] = 10
    with pytest.raises(ValidationError, match="client_ops_cap"):
        MarketRuleVersion.model_validate(data)
