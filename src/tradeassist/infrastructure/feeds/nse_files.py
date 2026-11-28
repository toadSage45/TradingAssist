"""Parsers for NSE's published F&O files on ``nsearchives`` (Phase 1.1).

Formats verified 2026-11-28 (golden copies in ``tests/golden/nse_files/``):

* ``content/fo/fo_secban.csv``: ``Securities in Ban For Trade Date 30-NOV-2026:`` then
  ``n,SYMBOL`` rows. The header date is checked: a ban list for another day is stale.
* ``content/nsccl/fao_participant_oi_DDMMYYYY.csv``: a title row with the as-of date, a
  header row, then Client / DII / FII / Pro / TOTAL rows (number of contracts).
"""

from __future__ import annotations

import csv
import io
import re
import zipfile
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from tradeassist.infrastructure.feeds.rss import parse_date

NSE_ARCHIVES = "https://nsearchives.nseindia.com"
FO_SECBAN_CURRENT = f"{NSE_ARCHIVES}/content/fo/fo_secban.csv"
_BAN_HEADER = re.compile(r"Securities in Ban For Trade Date\s+(\S+?):?\s*$", re.IGNORECASE)
_OI_TITLE = re.compile(r"as on\s+([A-Za-z]{3})\s+(\d{1,2}),\s*(\d{4})", re.IGNORECASE)


class NseFileError(ValueError):
    """The file is missing its header, for another date, or otherwise malformed."""


def participant_oi_url(day: date) -> str:
    return f"{NSE_ARCHIVES}/content/nsccl/fao_participant_oi_{day:%d%m%Y}.csv"


def fo_secban_archive_url(day: date) -> str:
    return f"{NSE_ARCHIVES}/archives/fo/sec_ban/fo_secban_{day:%d%m%Y}.csv"


@dataclass(frozen=True, slots=True)
class BanList:
    trade_date: date
    symbols: frozenset[str]


def parse_fo_secban(text: str) -> BanList:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    if not lines:
        raise NseFileError("empty ban list file")
    header = _BAN_HEADER.match(lines[0])
    trade_date = parse_date(header.group(1)) if header else None
    if trade_date is None:
        raise NseFileError(f"unexpected ban list header: {lines[0][:80]!r}")
    symbols = set()
    for line in lines[1:]:
        cells = [c.strip() for c in line.split(",")]
        if len(cells) >= 2 and cells[0].isdigit() and cells[1]:
            symbols.add(cells[1].upper())
        elif line.upper() not in ("NIL", "NONE"):
            raise NseFileError(f"unexpected ban list row: {line[:80]!r}")
    return BanList(trade_date, frozenset(symbols))


def require_ban_list_for(ban: BanList, trade_date: date) -> BanList:
    """Core risk feed: a ban list for any other date must stop trading (caller halts)."""
    if ban.trade_date != trade_date:
        raise NseFileError(f"ban list is for {ban.trade_date}, not {trade_date}")
    return ban


@dataclass(frozen=True, slots=True)
class ParticipantOI:
    future_index_long: int
    future_index_short: int
    future_stock_long: int
    future_stock_short: int
    option_index_call_long: int
    option_index_put_long: int
    option_index_call_short: int
    option_index_put_short: int


@dataclass(frozen=True, slots=True)
class ParticipantOIDay:
    as_of: date
    by_type: dict[str, ParticipantOI]  # Client / DII / FII / Pro


_OI_COLUMNS = {
    "future_index_long": "FUTURE INDEX LONG",
    "future_index_short": "FUTURE INDEX SHORT",
    "future_stock_long": "FUTURE STOCK LONG",
    "future_stock_short": "FUTURE STOCK SHORT",
    "option_index_call_long": "OPTION INDEX CALL LONG",
    "option_index_put_long": "OPTION INDEX PUT LONG",
    "option_index_call_short": "OPTION INDEX CALL SHORT",
    "option_index_put_short": "OPTION INDEX PUT SHORT",
}


def parse_participant_oi(text: str) -> ParticipantOIDay:
    rows = [r for r in csv.reader(io.StringIO(text.strip())) if any(c.strip() for c in r)]
    if len(rows) < 3:
        raise NseFileError("participant OI file too short")
    # The title row is quoted oddly (""...Nov 27, 2026""), so read the raw first line.
    title = _OI_TITLE.search(text.strip().splitlines()[0])
    as_of = parse_date(f"{title.group(2)}-{title.group(1)}-{title.group(3)}") if title else None
    if as_of is None:
        raise NseFileError("no as-of date in the participant OI title row")
    header = [" ".join(c.split()).upper() for c in rows[1]]
    try:
        index = {field: header.index(col) for field, col in _OI_COLUMNS.items()}
    except ValueError as exc:
        raise NseFileError(f"participant OI header changed: {header}") from exc
    by_type: dict[str, ParticipantOI] = {}
    for row in rows[2:]:
        kind = row[0].strip()
        if kind.upper() == "TOTAL":
            continue
        values = {field: int(row[i].strip()) for field, i in index.items()}
        by_type[kind] = ParticipantOI(**values)
    missing = {"Client", "DII", "FII", "Pro"} - set(by_type)
    if missing:
        raise NseFileError(f"participant OI rows missing: {sorted(missing)}")
    return ParticipantOIDay(as_of, by_type)


def bhavcopy_udiff_url(day: date) -> str:
    return f"{NSE_ARCHIVES}/content/cm/BhavCopy_NSE_CM_0_0_0_{day:%Y%m%d}_F_0000.csv.zip"


@dataclass(frozen=True, slots=True)
class BhavRow:
    symbol: str
    isin: str
    series: str
    open: int  # paise, raw (unadjusted)
    high: int
    low: int
    close: int
    prev_close: int
    volume: int
    traded_value_paise: int


def _paise(text: str) -> int:
    return int((Decimal(text.strip()) * 100).to_integral_value())


def parse_bhavcopy_udiff(
    raw: bytes, series: frozenset[str] = frozenset({"EQ"})
) -> dict[str, BhavRow]:
    """NSE UDiFF cash bhavcopy (zip or csv). Verified 2026-11-28 against Upstox daily bars."""
    if raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            raw = zf.read(zf.namelist()[0])
    rows: dict[str, BhavRow] = {}
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8", errors="replace")))
    required = {"TckrSymb", "ISIN", "SctySrs", "OpnPric", "ClsPric", "TtlTradgVol"}
    if not required <= set(reader.fieldnames or ()):
        raise NseFileError("bhavcopy header changed")
    for rec in reader:
        if rec["SctySrs"].strip() not in series:
            continue
        rows[rec["TckrSymb"].strip()] = BhavRow(
            rec["TckrSymb"].strip(), rec["ISIN"].strip(), rec["SctySrs"].strip(),
            _paise(rec["OpnPric"]), _paise(rec["HghPric"]), _paise(rec["LwPric"]),
            _paise(rec["ClsPric"]), _paise(rec["PrvsClsgPric"]), int(rec["TtlTradgVol"]),
            _paise(rec["TtlTrfVal"]),
        )  # fmt: skip
    return rows


def index_constituents_url(slug: str) -> str:
    """``slug`` like ``niftyit`` -> ind_niftyitlist.csv on nsearchives."""
    return f"{NSE_ARCHIVES}/content/indices/ind_{slug}list.csv"


def parse_index_constituents(text: str) -> dict[str, tuple[str, str]]:
    """symbol -> (ISIN, industry) from an NSE index constituent file."""
    out = {}
    for rec in csv.DictReader(io.StringIO(text)):
        out[rec["Symbol"].strip()] = (rec["ISIN Code"].strip(), rec["Industry"].strip())
    return out
