"""Parsers for broker/NSE instrument files and the merge into canonical instruments.

Verified file formats (downloaded 2026-11-28):

* Upstox ``NSE.json.gz``: list of dicts; ``segment`` NSE_EQ, ``instrument_type`` = series,
  ``tick_size`` in **paise**, ``cas_eligible`` bool, ``instrument_key`` = ``NSE_EQ|<ISIN>``.
* FYERS ``NSE_CM_sym_master.json``: dict keyed ``NSE:<SYM>-<SERIES>``; ``tickSize`` in
  **rupees**; ``isCasEligible``, ``upperPrice``/``lowerPrice`` (rupees), ``tradeStatus``,
  ``asmGsmVal``.
* Dhan ``api-scrip-master-detailed.csv``: ``TICK_SIZE`` in **paise**; ``ASM_GSM_FLAG``.
* NSE ``fo_mktlots.csv``: padded CSV, ``UNDERLYING, SYMBOL, <month lots...>``; indices first.
* NSE ``sec_list.csv``: ``Symbol, Series, Security Name, Band, Remarks`` (non-F&O fixed bands).
"""

from __future__ import annotations

import csv
import gzip
import io
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

import orjson

from tradeassist.domain.instruments import Instrument, MasterSnapshot
from tradeassist.domain.money import Paise

EQUITY_SERIES = frozenset({"EQ", "BE", "BZ", "SM", "ST"})
INDEX_SYMBOLS = frozenset({"NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50"})


def _rupees_to_paise(value: Any) -> Paise | None:
    if value in (None, "", "NA"):
        return None
    amount = Decimal(str(value)) * 100
    return Paise(int(amount.to_integral_value()))


def _maybe_gunzip(raw: bytes) -> bytes:
    return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw


@dataclass(frozen=True, slots=True)
class UpstoxRow:
    isin: str
    symbol: str
    name: str
    series: str
    tick_paise: Paise
    instrument_key: str
    cas_eligible: bool


def parse_upstox(raw: bytes) -> list[UpstoxRow]:
    rows: list[UpstoxRow] = []
    for item in orjson.loads(_maybe_gunzip(raw)):
        if item.get("segment") != "NSE_EQ" or item.get("instrument_type") not in EQUITY_SERIES:
            continue
        rows.append(
            UpstoxRow(
                isin=str(item["isin"]),
                symbol=str(item["trading_symbol"]),
                name=str(item.get("name", "")),
                series=str(item["instrument_type"]),
                tick_paise=Paise(int(Decimal(str(item["tick_size"])))),
                instrument_key=str(item["instrument_key"]),
                cas_eligible=bool(item.get("cas_eligible", False)),
            )
        )
    return rows


@dataclass(frozen=True, slots=True)
class FyersRow:
    isin: str
    symbol: str
    series: str
    ticker: str
    tick_paise: Paise
    cas_eligible: bool
    trade_active: bool
    upper_paise: Paise | None
    lower_paise: Paise | None
    surveillance: str | None


def parse_fyers(raw: bytes) -> list[FyersRow]:
    rows: list[FyersRow] = []
    data: Mapping[str, Mapping[str, Any]] = orjson.loads(raw)
    for ticker, item in data.items():
        if item.get("exSeries") not in EQUITY_SERIES or not item.get("isin"):
            continue
        tick = _rupees_to_paise(item.get("tickSize"))
        rows.append(
            FyersRow(
                isin=str(item["isin"]),
                symbol=str(item["exSymbol"]),
                series=str(item["exSeries"]),
                ticker=ticker,
                tick_paise=tick if tick is not None else Paise(0),
                cas_eligible=bool(item.get("isCasEligible", False)),
                trade_active=item.get("tradeStatus") == 1,
                upper_paise=_rupees_to_paise(item.get("upperPrice")),
                lower_paise=_rupees_to_paise(item.get("lowerPrice")),
                surveillance=str(item["asmGsmVal"]) if item.get("asmGsmVal") else None,
            )
        )
    return rows


@dataclass(frozen=True, slots=True)
class DhanRow:
    isin: str
    symbol: str
    security_id: str
    tick_paise: Paise
    surveillance: str | None


def parse_dhan(text: str) -> list[DhanRow]:
    rows: list[DhanRow] = []
    for rec in csv.DictReader(io.StringIO(text)):
        if rec.get("EXCH_ID") != "NSE" or rec.get("SEGMENT") != "E":
            continue
        if rec.get("SERIES") not in EQUITY_SERIES or rec.get("ISIN") in (None, "", "NA"):
            continue
        flag = rec.get("ASM_GSM_FLAG", "N")
        category = rec.get("ASM_GSM_CATEGORY", "NA")
        rows.append(
            DhanRow(
                isin=rec["ISIN"],
                symbol=rec["UNDERLYING_SYMBOL"],
                security_id=rec["SECURITY_ID"],
                tick_paise=Paise(int(Decimal(rec["TICK_SIZE"]))),
                surveillance=category if flag not in ("N", "", None) and category != "NA" else None,
            )
        )
    return rows


def parse_fo_mktlots(text: str) -> dict[str, int]:
    """Stock F&O underlyings -> near-month lot size (indices excluded)."""
    lots: dict[str, int] = {}
    reader = csv.reader(io.StringIO(text))
    next(reader, None)
    for row in reader:
        cells = [c.strip() for c in row]
        if len(cells) < 3 or not cells[1] or cells[1] in INDEX_SYMBOLS:
            continue
        near = next((c for c in cells[2:] if c), None)
        if near is not None and near.isdigit():
            lots[cells[1]] = int(near)
    return lots


def parse_sec_list(text: str) -> dict[tuple[str, str], int]:
    """(symbol, series) -> fixed price band percent."""
    bands: dict[tuple[str, str], int] = {}
    for rec in csv.DictReader(io.StringIO(text)):
        band = (rec.get("Band") or "").strip()
        if band.isdigit():
            bands[(rec["Symbol"].strip(), rec["Series"].strip())] = int(band)
    return bands


def parse_sec_list_names(text: str) -> dict[tuple[str, str], str]:
    """(symbol, series) -> legal name, e.g. KHFM HOSPITALITY AND FACILITY ... LIMITED."""
    return {
        (rec["Symbol"].strip(), rec["Series"].strip()): " ".join(rec["Security Name"].split())
        for rec in csv.DictReader(io.StringIO(text))
        if rec.get("Security Name")
    }


def parse_dhan_bse_codes(text: str) -> dict[str, str]:
    """ISIN -> BSE scrip code, from Dhan's BSE equity rows (SECURITY_ID is the scrip code)."""
    codes: dict[str, str] = {}
    for rec in csv.DictReader(io.StringIO(text)):
        if rec.get("EXCH_ID") == "BSE" and rec.get("SEGMENT") == "E":
            isin = rec.get("ISIN") or ""
            if len(isin) == 12 and rec.get("SECURITY_ID"):
                codes.setdefault(isin, rec["SECURITY_ID"])
    return codes


def merge_master(
    trading_date: date,
    upstox: Iterable[UpstoxRow],
    fyers: Iterable[FyersRow],
    dhan: Iterable[DhanRow],
    fo_lots: Mapping[str, int],
    bands: Mapping[tuple[str, str], int],
    legal_names: Mapping[tuple[str, str], str] | None = None,
    bse_codes: Mapping[str, str] | None = None,
) -> MasterSnapshot:
    """Upstox (data broker) is the base; other sources enrich and cross-check."""
    fy = {r.isin: r for r in fyers}
    dh = {r.isin: r for r in dhan}
    warnings: list[str] = []
    instruments: dict[str, Instrument] = {}
    for up in upstox:
        f = fy.get(up.isin)
        d = dh.get(up.isin)
        is_fo = up.series == "EQ" and up.symbol in fo_lots
        for source, flag in (("upstox", up.cas_eligible), ("fyers", f.cas_eligible if f else None)):
            if flag is not None and flag != is_fo:
                warnings.append(f"{up.symbol}: {source} cas flag {flag} != fo_mktlots {is_fo}")
        for source, tick in (
            ("fyers", f.tick_paise if f else None),
            ("dhan", d.tick_paise if d else None),
        ):
            if tick is not None and tick != up.tick_paise:
                warnings.append(f"{up.symbol}: {source} tick {tick} != upstox {up.tick_paise}")
        tokens = {"upstox": up.instrument_key}
        if f:
            tokens["fyers"] = f.ticker
        if d:
            tokens["dhan"] = d.security_id
        if bse_codes and up.isin in bse_codes:
            tokens["bse"] = bse_codes[up.isin]
        instruments[up.isin] = Instrument(
            isin=up.isin,
            symbol=up.symbol,
            name=up.name,
            series=up.series,
            tick_paise=up.tick_paise,
            is_fo_underlying=is_fo,
            is_cas_eligible=is_fo,
            trade_active=f.trade_active if f else True,
            fo_lot_size=fo_lots.get(up.symbol) if is_fo else None,
            upper_circuit_paise=f.upper_paise if f else None,
            lower_circuit_paise=f.lower_paise if f else None,
            price_band_pct=bands.get((up.symbol, up.series)),
            surveillance=(f.surveillance if f else None) or (d.surveillance if d else None),
            broker_tokens=tokens,
            legal_name=(legal_names or {}).get((up.symbol, up.series)),
        )
    return MasterSnapshot(trading_date, instruments, tuple(sorted(warnings)))
