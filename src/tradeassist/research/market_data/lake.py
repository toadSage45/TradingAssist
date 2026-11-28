"""Hive-partitioned Parquet lake for 1-minute bars (Phase 2.1).

Layout: ``<root>/exchange=NSE/segment=EQ/bar=1m/year=YYYY/month=MM/YYYY-MM-DD.parquet``,
one file per trading day with every symbol, sorted ``(symbol, ts)``, ZSTD, row groups of
~65k rows, integer paise, ``ts`` = bar start (IST). Merges are idempotent: DuckDB upserts
on ``(symbol, ts)``; a broker-API bar is never replaced by a WebSocket-built one. Files are
written to a temp name and swapped in atomically; ``manifest.json`` records each day.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import duckdb
import orjson
import polars as pl

from tradeassist.research.market_data.history import HistBar

SOURCE_API = "upstox_api"
SOURCE_WS = "ws"
_SCHEMA = """
CREATE TABLE bars (
    symbol VARCHAR NOT NULL, isin VARCHAR NOT NULL, ts TIMESTAMPTZ NOT NULL,
    open BIGINT NOT NULL, high BIGINT NOT NULL, low BIGINT NOT NULL, close BIGINT NOT NULL,
    volume BIGINT NOT NULL, oi BIGINT NOT NULL, no_trade BOOLEAN NOT NULL,
    source VARCHAR NOT NULL, is_adjusted BOOLEAN NOT NULL, available_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (symbol, ts)
)
"""
_COLUMNS = (
    "symbol", "isin", "ts", "open", "high", "low", "close", "volume", "oi", "no_trade",
    "source", "is_adjusted", "available_at",
)  # fmt: skip


_SELECT_EXISTING = f"INSERT INTO bars SELECT {', '.join(_COLUMNS)} FROM read_parquet(?)"  # noqa: S608
_INSERT_INCOMING = f"INSERT INTO incoming VALUES ({', '.join('?' * len(_COLUMNS))})"  # noqa: S608
_UPSERT = (
    "INSERT INTO bars SELECT * FROM incoming ON CONFLICT (symbol, ts) DO UPDATE SET "  # noqa: S608
    + ", ".join(f"{c} = excluded.{c}" for c in _COLUMNS if c not in ("symbol", "ts"))
    + f" WHERE excluded.source = '{SOURCE_API}' OR bars.source <> '{SOURCE_API}'"
)


def _scalar(con: duckdb.DuckDBPyConnection, sql: str) -> int:
    row = con.execute(sql).fetchone()
    return int(row[0]) if row else 0


@dataclass(frozen=True, slots=True)
class SymbolBars:
    symbol: str
    isin: str
    bars: Sequence[HistBar]
    source: str = SOURCE_API
    is_adjusted: bool = True  # Upstox history: split/bonus adjusted


class MinuteLake:
    def __init__(self, root: Path) -> None:
        self.root = root

    def path_for(self, day: date) -> Path:
        return (
            self.root / "exchange=NSE" / "segment=EQ" / "bar=1m" / f"year={day.year}"
            / f"month={day.month:02d}" / f"{day.isoformat()}.parquet"
        )  # fmt: skip

    def write_day(self, day: date, batches: Iterable[SymbolBars], available_at: datetime) -> int:
        path = self.path_for(day)
        path.parent.mkdir(parents=True, exist_ok=True)
        con = duckdb.connect()
        try:
            con.execute("SET TimeZone = 'Asia/Kolkata'")
            con.execute(_SCHEMA)
            # All SQL below is built from module constants (column names, source labels)
            # and our own lake path; data values always go through parameters.
            if path.exists():
                con.execute(_SELECT_EXISTING, [str(path)])
            rows = [
                (b.symbol, b.isin, bar.ts, bar.open, bar.high, bar.low, bar.close, bar.volume,
                 bar.oi, bar.volume == 0, b.source, b.is_adjusted, available_at)
                for b in batches
                for bar in b.bars
                if bar.ts.date() == day
            ]  # fmt: skip
            con.execute("CREATE TEMP TABLE incoming AS SELECT * FROM bars LIMIT 0")
            con.executemany(_INSERT_INCOMING, rows)
            con.execute(_UPSERT)
            tmp = path.with_suffix(".parquet.tmp")
            target = str(tmp).replace("'", "''")
            con.execute(
                f"COPY (SELECT * FROM bars ORDER BY symbol, ts) TO '{target}'"  # noqa: S608
                " (FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 65536)"
            )
            count = _scalar(con, "SELECT count(*) FROM bars")
            symbols = _scalar(con, "SELECT count(DISTINCT symbol) FROM bars")
        finally:
            con.close()
        os.replace(tmp, path)
        self._manifest(day, count, symbols, available_at)
        return count

    def _manifest(self, day: date, rows: int, symbols: int, at: datetime) -> None:
        path = self.root / "manifest.json"
        data = orjson.loads(path.read_bytes()) if path.exists() else {}
        data[day.isoformat()] = {"rows": rows, "symbols": symbols, "updated_at": at.isoformat()}
        tmp = path.with_suffix(".json.tmp")
        tmp.write_bytes(orjson.dumps(dict(sorted(data.items())), option=orjson.OPT_INDENT_2))
        os.replace(tmp, path)

    def read(self, symbols: Sequence[str], start: date, end: date) -> pl.DataFrame:
        """Bars for ``symbols`` between two dates, explicitly sorted (never rely on file order)."""
        files = [
            str(self.path_for(d))
            for d in pl.date_range(start, end, eager=True).to_list()
            if self.path_for(d).exists()
        ]
        if not files:
            return pl.DataFrame(schema={c: pl.Utf8 for c in ("symbol",)})
        frame = pl.scan_parquet(files).filter(pl.col("symbol").is_in(list(symbols))).collect()
        return frame.sort(["symbol", "ts"], maintain_order=True)
