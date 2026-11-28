from __future__ import annotations

from pathlib import Path

import pytest

from tradeassist.config.calendar import NseCalendar
from tradeassist.config.market_rules import MarketRulesRegistry, load_market_rules

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def market_rules() -> MarketRulesRegistry:
    return load_market_rules(ROOT / "config" / "market_rules.yaml")


@pytest.fixture(scope="session")
def calendar() -> NseCalendar:
    return NseCalendar.load(ROOT / "config" / "nse_calendar_overrides.yaml")
