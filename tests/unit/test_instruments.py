from __future__ import annotations

import dataclasses
import gzip
from datetime import date
from pathlib import Path

import pytest

from tradeassist.domain.instruments import (
    ANCHOR_ISINS,
    Instrument,
    MasterGateError,
    MasterSnapshot,
    check_invariants,
    diff_masters,
    is_master_current,
)
from tradeassist.domain.money import Paise
from tradeassist.infrastructure.instruments.parsers import (
    merge_master,
    parse_dhan,
    parse_fo_mktlots,
    parse_fyers,
    parse_sec_list,
    parse_upstox,
)
from tradeassist.infrastructure.instruments.refresh import build_master

GOLDEN = Path(__file__).resolve().parents[1] / "golden" / "instruments"
DAY = date(2026, 11, 30)
RELIANCE, INFY, IDEA = "INE002A01018", "INE009A01021", "INE669E01016"
AAATECH, CENTURY = "INE0D0U01013", "INE253B01015"


def _raw() -> dict[str, bytes]:
    return {
        "upstox": gzip.compress((GOLDEN / "upstox_nse_sample.json").read_bytes()),
        "fyers": (GOLDEN / "fyers_nse_cm_sample.json").read_bytes(),
        "dhan": (GOLDEN / "dhan_scrip_master_sample.csv").read_bytes(),
        "fo_mktlots": (GOLDEN / "fo_mktlots_sample.csv").read_bytes(),
        "sec_list": (GOLDEN / "sec_list_sample.csv").read_bytes(),
    }


def _golden_master() -> MasterSnapshot:
    raw = _raw()
    return merge_master(
        DAY,
        upstox=parse_upstox(raw["upstox"]),
        fyers=parse_fyers(raw["fyers"]),
        dhan=parse_dhan(raw["dhan"].decode()),
        fo_lots=parse_fo_mktlots(raw["fo_mktlots"].decode()),
        bands=parse_sec_list(raw["sec_list"].decode()),
    )


def test_upstox_skips_indices_and_reads_gzip() -> None:
    rows = parse_upstox(_raw()["upstox"])
    assert sorted(r.symbol for r in rows) == ["21STCENMGM", "AAATECH", "IDEA", "INFY", "RELIANCE"]
    assert next(r for r in rows if r.symbol == "RELIANCE").instrument_key == f"NSE_EQ|{RELIANCE}"


def test_tick_units_agree_across_sources() -> None:
    raw = _raw()
    for rows in (
        parse_upstox(raw["upstox"]),
        parse_fyers(raw["fyers"]),
        parse_dhan(raw["dhan"].decode()),
    ):
        ticks = {r.symbol: r.tick_paise for r in rows}
        assert ticks["RELIANCE"] == 10
        assert ticks["IDEA"] == 1


def test_fo_lots_exclude_indices() -> None:
    lots = parse_fo_mktlots(_raw()["fo_mktlots"].decode())
    assert lots == {"INFY": 400, "RELIANCE": 500, "IDEA": 71475}


def test_sec_list_bands() -> None:
    bands = parse_sec_list(_raw()["sec_list"].decode())
    assert bands == {("21STCENMGM", "BE"): 5, ("AAATECH", "EQ"): 20}


def test_merged_master() -> None:
    master = _golden_master()
    rel = master.instruments[RELIANCE]
    assert rel.is_fo_underlying
    assert rel.is_cas_eligible
    assert rel.fo_lot_size == 500
    assert rel.mis_eligible
    assert rel.upper_circuit_paise == 152080
    assert rel.broker_tokens == {
        "upstox": f"NSE_EQ|{RELIANCE}",
        "fyers": "NSE:RELIANCE-EQ",
        "dhan": "2885",
    }
    assert master.instruments[IDEA].fo_lot_size == 71475
    aaa = master.instruments[AAATECH]
    assert aaa.price_band_pct == 20
    assert not aaa.is_fo_underlying
    assert aaa.surveillance is not None
    assert not aaa.mis_eligible
    assert not master.instruments[CENTURY].mis_eligible  # BE series
    assert master.warnings == ()


def test_merge_warns_on_source_disagreement() -> None:
    raw = _raw()
    upstox = [
        dataclasses.replace(r, tick_paise=Paise(5)) if r.symbol == "INFY" else r
        for r in parse_upstox(raw["upstox"])
    ]
    master = merge_master(
        DAY,
        upstox=upstox,
        fyers=parse_fyers(raw["fyers"]),
        dhan=parse_dhan(raw["dhan"].decode()),
        fo_lots={"RELIANCE": 500, "IDEA": 71475},  # INFY dropped from F&O
        bands={},
    )
    assert "INFY: dhan tick 10 != upstox 5" in master.warnings
    assert "INFY: upstox cas flag True != fo_mktlots False" in master.warnings


def _inst(
    isin: str, symbol: str, *, series: str = "EQ", fo: bool = False, tick: int = 5
) -> Instrument:
    return Instrument(isin, symbol, symbol, series, Paise(tick), fo, fo, True)


def _universe(n_eq: int = 2000, n_fo: int = 200) -> dict[str, Instrument]:
    items = {f"INX{i:09d}": _inst(f"INX{i:09d}", f"S{i}", fo=i < n_fo) for i in range(n_eq)}
    for isin in ANCHOR_ISINS:
        items[isin] = _inst(isin, isin[-4:])
    return items


def test_gate_accepts_sane_master() -> None:
    check_invariants(MasterSnapshot(DAY, _universe()), MasterSnapshot(DAY, _universe()))


@pytest.mark.parametrize(
    ("universe", "message"),
    [
        (_universe(n_eq=500), "EQ instruments"),
        ({k: v for k, v in _universe().items() if k != RELIANCE}, "anchor ISINs missing"),
        (_universe(n_fo=20), "F&O underlyings"),
        (
            {**_universe(), "INXBAD000001": _inst("INXBAD000001", "BAD", tick=0)},
            "non-positive tick",
        ),
    ],
)
def test_gate_rejects(universe: dict[str, Instrument], message: str) -> None:
    with pytest.raises(MasterGateError, match=message):
        check_invariants(MasterSnapshot(DAY, universe), None)


def test_gate_rejects_mass_disappearance() -> None:
    previous = MasterSnapshot(DAY, _universe(n_eq=2400))
    with pytest.raises(MasterGateError, match="disappeared"):
        check_invariants(MasterSnapshot(DAY, _universe(n_eq=2000)), previous)


def test_golden_sample_fails_gate_as_too_small() -> None:
    with pytest.raises(MasterGateError, match="EQ instruments"):
        build_master(DAY, _raw(), None)


def test_diff() -> None:
    old = MasterSnapshot(
        DAY,
        {
            "A": _inst("A", "ZOMATO"),
            "B": _inst("B", "SMALLCO"),
            "C": _inst("C", "TICKY", tick=5),
            "D": _inst("D", "GONE"),
        },
    )
    new = MasterSnapshot(
        DAY,
        {
            "A": _inst("A", "ETERNAL"),
            "B": _inst("B", "SMALLCO", series="BE"),
            "C": _inst("C", "TICKY", tick=10, fo=True),
            "E": _inst("E", "NEWCO"),
        },
    )
    diff = diff_masters(old, new)
    assert diff.added == ("NEWCO",)
    assert diff.removed == ("GONE",)
    assert diff.renamed == (("ZOMATO", "ETERNAL"),)
    assert diff.series_changes == (("SMALLCO", "EQ", "BE"),)
    assert diff.tick_changes == (("TICKY", 5, 10),)
    assert diff.cas_changes == (("TICKY", True),)
    assert not diff.is_empty
    assert diff_masters(new, new).is_empty


def test_master_currency_gate() -> None:
    assert is_master_current(MasterSnapshot(DAY, {}), DAY)
    assert not is_master_current(MasterSnapshot(date(2026, 11, 27), {}), DAY)
    assert not is_master_current(None, DAY)
