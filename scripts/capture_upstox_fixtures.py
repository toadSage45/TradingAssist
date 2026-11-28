"""D03 setup-day check: capture real Upstox responses as golden fixtures (you run this).

Usage (token from your sops-decrypted secrets, never typed into a file):
    TRADEASSIST_UPSTOX_ANALYTICS_TOKEN=... uv run python scripts/capture_upstox_fixtures.py

Writes tests/golden/upstox/{fii,dii,quotes}.json and prints which documented fields were
present. Run once between 09:08 and 09:12 IST on a trading day so the pre-open fields
(IEP, IEQ, total_sell_quantity) are populated. Responses contain market data only.
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import orjson

from tradeassist.adapters.data.upstox import BASE
from tradeassist.core.clock import RealClock
from tradeassist.infrastructure.http.client import PoliteHttpClient
from tradeassist.infrastructure.http.hosts import make_async_client

OUT = Path(__file__).resolve().parents[1] / "tests" / "golden" / "upstox"
KEYS = "NSE_EQ%7CINE002A01018,NSE_EQ%7CINE009A01021,NSE_EQ%7CINE040A01034"
FIELDS = (
    "indicative_equilibrium_price",
    "indicative_equilibrium_quantity",
    "indicative_imbalance_quantity_total",
    "total_buy_quantity",
    "total_sell_quantity",
    "prev_close_price",
)


async def main() -> int:
    token = os.environ.get("TRADEASSIST_UPSTOX_ANALYTICS_TOKEN")
    if not token:
        print("set TRADEASSIST_UPSTOX_ANALYTICS_TOKEN")
        return 2
    http = PoliteHttpClient(RealClock(), make_async_client())
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
    OUT.mkdir(parents=True, exist_ok=True)
    paths = {
        "fii": "/v2/market/fii?data_type=NSE_EQ%7CCASH&interval=1D",
        "dii": "/v2/market/dii?data_type=NSE_EQ%7CCASH&interval=1D",
        "quotes": f"/v3/market-quote/quotes?instrument_key={KEYS}",
    }
    for name, path in paths.items():
        result = await http.get(BASE + path, headers=headers)
        print(f"{name}: HTTP {result.status}")
        if result.ok:
            (OUT / f"{name}.json").write_bytes(
                orjson.dumps(orjson.loads(result.content), option=orjson.OPT_INDENT_2)
            )
    quotes = OUT / "quotes.json"
    if quotes.exists():
        data = orjson.loads(quotes.read_bytes()).get("data", {})
        for key, item in data.items():
            present = [f for f in FIELDS if f in item]
            print(f"  {key}: present={present} missing={[f for f in FIELDS if f not in item]}")
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
