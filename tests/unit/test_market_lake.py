from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import orjson

from tradeassist.core.clock import IST
from tradeassist.infrastructure.feeds.nse_files import (
    bhavcopy_udiff_url,
    index_constituents_url,
    parse_bhavcopy_udiff,
    parse_index_constituents,
)
from tradeassist.infrastructure.http.hosts import HostPolicy
from tradeassist.research.market_data.history import parse_candles
from tradeassist.research.market_data.lake import SOURCE_WS, MinuteLake, SymbolBars
from tradeassist.research.market_data.quality import Issue, check_day

GOLDEN = Path(__file__).resolve().parents[1] / "golden"
DAY = date(2026, 11, 27)
NOW = datetime(2026, 11, 27, 17, 0, tzinfo=IST)
BARS = parse_candles(
    orjson.loads((GOLDEN / "upstox" / "history_reliance_1m_20261127.json").read_bytes())
)
BHAV = parse_bhavcopy_udiff(
    (GOLDEN / "nse_files" / "bhavcopy_udiff_20261127_sample.csv").read_bytes()
)


def test_bhavcopy_and_constituents() -> None:
    rel = BHAV["RELIANCE"]
    assert (rel.isin, rel.close, rel.prev_close, rel.volume) == (
        "INE002A01018",
        138260,
        139620,
        12_173_225,
    )
    it = parse_index_constituents((GOLDEN / "nse_files" / "ind_niftyitlist.csv").read_text())
    assert it["HCLTECH"] == ("INE860A01027", "Information Technology")
    HostPolicy().check(bhavcopy_udiff_url(DAY))
    HostPolicy().check(index_constituents_url("niftyit"))


def test_real_day_passes_quality_and_matches_bhavcopy() -> None:
    quality = check_day("RELIANCE", BARS, prev_close=139620, bhav=BHAV["RELIANCE"])
    assert quality.usable, quality.issues


def test_quality_flags_defects() -> None:
    short = check_day("X", BARS[:300])
    assert (Issue.FEW_BARS, "300/375") in short.issues
    assert not short.usable
    broken = [replace(BARS[0], high=BARS[0].low - 1), *BARS[1:]]
    assert any(i is Issue.OHLC_INVALID for i, _ in check_day("X", broken).issues)
    flat = [
        replace(b, open=139000, high=139000, low=139000, close=139000) for b in BARS[:30]
    ] + BARS[30:]
    assert any(i is Issue.CIRCUIT_LOCKED for i, _ in check_day("X", flat).issues)
    assert not check_day("X", BARS, prev_close=100_000).usable  # +38 % without an action
    assert check_day("X", BARS, prev_close=100_000, has_corporate_action=True).usable
    wrong_close = replace(BHAV["RELIANCE"], close=150_000)
    assert any(i is Issue.CLOSE_MISMATCH for i, _ in check_day("X", BARS, bhav=wrong_close).issues)


def test_lake_merge_is_idempotent_and_prefers_api(tmp_path: Path) -> None:
    lake = MinuteLake(tmp_path)
    batch = SymbolBars("RELIANCE", "INE002A01018", BARS)
    assert lake.write_day(DAY, [batch], NOW) == 375
    assert lake.write_day(DAY, [batch], NOW) == 375  # re-run changes nothing
    path = lake.path_for(DAY)
    assert path.parts[-6:] == (
        "exchange=NSE",
        "segment=EQ",
        "bar=1m",
        "year=2026",
        "month=11",
        "2026-11-27.parquet",
    )
    ws = [replace(b, close=b.close + 5) for b in BARS[:10]]
    lake.write_day(DAY, [SymbolBars("RELIANCE", "INE002A01018", ws, source=SOURCE_WS)], NOW)
    frame = lake.read(["RELIANCE"], DAY, DAY)
    assert frame.height == 375
    assert frame["close"][0] == BARS[0].close  # WebSocket bar did not overwrite the API bar
    assert frame["ts"].is_sorted()
    other = SymbolBars("INFY", "INE009A01021", [replace(b, close=b.close // 2) for b in BARS])
    assert lake.write_day(DAY, [other], NOW) == 750
    assert lake.read(["INFY"], DAY, DAY).height == 375
    manifest = orjson.loads((tmp_path / "manifest.json").read_bytes())
    assert manifest["2026-11-27"]["symbols"] == 2


def test_api_bar_replaces_earlier_ws_bar(tmp_path: Path) -> None:
    lake = MinuteLake(tmp_path)
    ws = [replace(b, close=b.close + 5) for b in BARS]
    lake.write_day(DAY, [SymbolBars("RELIANCE", "INE002A01018", ws, source=SOURCE_WS)], NOW)
    lake.write_day(DAY, [SymbolBars("RELIANCE", "INE002A01018", BARS)], NOW)
    frame = lake.read(["RELIANCE"], DAY, DAY)
    assert frame["close"].to_list() == [b.close for b in BARS]
    assert set(frame["source"].to_list()) == {"upstox_api"}
