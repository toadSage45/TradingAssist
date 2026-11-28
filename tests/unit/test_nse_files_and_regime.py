from __future__ import annotations

from datetime import date
from pathlib import Path

import pytest

from tradeassist.domain.fii_regime import (
    CashFlowDay,
    IndexFuturesOI,
    Regime,
    RegimeMode,
    compute_fii_regime,
)
from tradeassist.infrastructure.feeds.nse_files import (
    NseFileError,
    parse_fo_secban,
    parse_participant_oi,
    participant_oi_url,
    require_ban_list_for,
)
from tradeassist.infrastructure.http.hosts import HostPolicy

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "nse_files"


def test_ban_list() -> None:
    ban = parse_fo_secban((GOLDEN / "fo_secban_30112026.csv").read_text())
    assert ban.trade_date == date(2026, 11, 30)
    assert ban.symbols == {"APLAPOLLO", "MANAPPURAM"}
    assert require_ban_list_for(ban, date(2026, 11, 30)) is ban
    with pytest.raises(NseFileError, match="not 2026-12-01"):
        require_ban_list_for(ban, date(2026, 12, 1))


def test_empty_and_broken_ban_lists() -> None:
    assert parse_fo_secban("Securities in Ban For Trade Date 01-DEC-2026:\n").symbols == frozenset()
    assert (
        parse_fo_secban("Securities in Ban For Trade Date 01-DEC-2026:\nNIL\n").symbols
        == frozenset()
    )
    with pytest.raises(NseFileError):
        parse_fo_secban("<html>Access denied</html>")
    with pytest.raises(NseFileError):
        parse_fo_secban("Securities in Ban For Trade Date 01-DEC-2026:\n<html>")


def test_participant_oi() -> None:
    day = parse_participant_oi((GOLDEN / "fao_participant_oi_27112026.csv").read_text())
    assert day.as_of == date(2026, 11, 27)
    fii = day.by_type["FII"]
    assert (fii.future_index_long, fii.future_index_short) == (36644, 129516)
    assert day.by_type["Client"].future_index_long == 160847
    with pytest.raises(NseFileError):
        parse_participant_oi("Client Type,Future Index Long\nFII,1\n")


def test_archive_urls_are_compliant() -> None:
    url = participant_oi_url(date(2026, 11, 27))
    assert url.endswith("fao_participant_oi_27112026.csv")
    HostPolicy().check(url)


def _oi(
    fii_long: int, fii_short: int, client_long: int = 100, client_short: int = 100
) -> IndexFuturesOI:
    return IndexFuturesOI(fii_long, fii_short, client_long, client_short)


def test_regime_real_file_is_risk_off() -> None:
    # 27-Nov-2026: FII index futures 22% long (strongly short) -> at least -2.
    oi = [_oi(36644, 129516, 160847, 71429)] * 6
    result = compute_fii_regime(oi, None, is_expiry_or_rollover=False)
    assert result.mode is RegimeMode.OI_ONLY
    assert result.fii_long_pct == 0.221
    # -2 (long %) + 0 (no 5-day change) - 1 (FII 22% vs client 69% long) = -3
    assert (result.score, result.regime) == (-3, Regime.RISK_OFF)


def test_regime_full_mode_and_damping() -> None:
    history = [_oi(60_000, 40_000)] * 5 + [_oi(90_000, 40_000, 40, 60)]
    cash = [CashFlowDay(1_000, 200), CashFlowDay(900, 100), CashFlowDay(800, -50)]
    full = compute_fii_regime(history, cash, is_expiry_or_rollover=False)
    # long% 0.69 -> +2, net change +30k -> +2, cash 2,700 cr -> +1, spread 0.29 -> +1
    assert (full.mode, full.score, full.regime) == (RegimeMode.FULL, 6, Regime.RISK_ON)
    damped = compute_fii_regime(history, cash, is_expiry_or_rollover=True)
    assert (damped.score, damped.regime, damped.damped) == (3, Regime.RISK_ON, True)


def test_regime_needs_history() -> None:
    result = compute_fii_regime([_oi(1, 1)] * 5, None, False)
    assert (result.mode, result.regime) == (RegimeMode.INSUFFICIENT_HISTORY, Regime.NEUTRAL)
