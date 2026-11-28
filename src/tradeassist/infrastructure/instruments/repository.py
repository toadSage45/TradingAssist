"""Persist and load the instrument master (atomic daily swap)."""

from __future__ import annotations

import dataclasses
from datetime import date

import asyncpg
import orjson

from tradeassist.domain.instruments import Instrument, MasterDiff, MasterSnapshot
from tradeassist.domain.money import Paise

_COLUMNS = (
    "isin",
    "symbol",
    "name",
    "series",
    "tick_paise",
    "is_fo_underlying",
    "is_cas_eligible",
    "trade_active",
    "fo_lot_size",
    "upper_circuit_paise",
    "lower_circuit_paise",
    "price_band_pct",
    "surveillance",
    "broker_tokens",
    "master_date",
    "legal_name",
)


def _record(i: Instrument, trading_date: date) -> tuple[object, ...]:
    return (
        i.isin,
        i.symbol,
        i.name,
        i.series,
        int(i.tick_paise),
        i.is_fo_underlying,
        i.is_cas_eligible,
        i.trade_active,
        i.fo_lot_size,
        i.upper_circuit_paise,
        i.lower_circuit_paise,
        i.price_band_pct,
        i.surveillance,
        orjson.dumps(dict(i.broker_tokens)).decode(),
        trading_date,
        i.legal_name,
    )


async def apply_master(
    pool: asyncpg.Pool, snapshot: MasterSnapshot, diff: MasterDiff | None
) -> None:
    """Replace the current master in ONE transaction and record the run."""
    eq_count = sum(1 for i in snapshot.instruments.values() if i.series == "EQ")
    async with pool.acquire() as conn, conn.transaction():
        await conn.execute("DELETE FROM public.instruments")
        await conn.copy_records_to_table(
            "instruments",
            schema_name="public",
            columns=_COLUMNS,
            records=[_record(i, snapshot.trading_date) for i in snapshot.instruments.values()],
        )
        for old_symbol, new_symbol in diff.renamed if diff else ():
            await conn.execute(
                "UPDATE public.instrument_symbol_history SET valid_to = $2"
                " WHERE symbol = $1 AND valid_to IS NULL",
                old_symbol,
                snapshot.trading_date,
            )
            isin = next(i.isin for i in snapshot.instruments.values() if i.symbol == new_symbol)
            await conn.execute(
                "INSERT INTO public.instrument_symbol_history (isin, symbol, valid_from)"
                " VALUES ($1, $2, $3) ON CONFLICT DO NOTHING",
                isin,
                new_symbol,
                snapshot.trading_date,
            )
        await conn.execute(
            "INSERT INTO public.instrument_symbol_history (isin, symbol, valid_from)"
            " SELECT isin, symbol, master_date FROM public.instruments i"
            " WHERE NOT EXISTS (SELECT 1 FROM public.instrument_symbol_history h"
            "                   WHERE h.isin = i.isin AND h.valid_to IS NULL)"
        )
        await conn.execute(
            "INSERT INTO public.instrument_master_runs"
            " (trading_date, status, eq_count, warnings, diff)"
            " VALUES ($1, 'APPLIED', $2, $3::jsonb, $4::jsonb)"
            " ON CONFLICT (trading_date) DO UPDATE SET status = 'APPLIED',"
            " eq_count = EXCLUDED.eq_count, warnings = EXCLUDED.warnings, diff = EXCLUDED.diff",
            snapshot.trading_date,
            eq_count,
            orjson.dumps(list(snapshot.warnings)).decode(),
            orjson.dumps(dataclasses.asdict(diff) if diff else {}).decode(),
        )


async def record_rejection(pool: asyncpg.Pool, trading_date: date, reason: str) -> None:
    await pool.execute(
        "INSERT INTO public.instrument_master_runs"
        " (trading_date, status, eq_count, warnings, diff, detail)"
        " VALUES ($1, 'REJECTED', 0, '[]', '{}', $2)"
        " ON CONFLICT (trading_date) DO UPDATE SET status = 'REJECTED', detail = EXCLUDED.detail",
        trading_date,
        reason,
    )


async def load_master(pool: asyncpg.Pool) -> MasterSnapshot | None:
    rows = await pool.fetch(f"SELECT {', '.join(_COLUMNS)} FROM public.instruments")  # noqa: S608
    if not rows:
        return None
    instruments = {
        r["isin"].strip(): Instrument(
            isin=r["isin"].strip(),
            symbol=r["symbol"],
            name=r["name"],
            series=r["series"],
            tick_paise=Paise(r["tick_paise"]),
            is_fo_underlying=r["is_fo_underlying"],
            is_cas_eligible=r["is_cas_eligible"],
            trade_active=r["trade_active"],
            fo_lot_size=r["fo_lot_size"],
            upper_circuit_paise=r["upper_circuit_paise"],
            lower_circuit_paise=r["lower_circuit_paise"],
            price_band_pct=r["price_band_pct"],
            surveillance=r["surveillance"],
            broker_tokens=orjson.loads(r["broker_tokens"]),
            legal_name=r["legal_name"],
        )
        for r in rows
    }
    return MasterSnapshot(rows[0]["master_date"], instruments)
