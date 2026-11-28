from __future__ import annotations

from pathlib import Path

import pytest
from scripts.ast_guardrails import check_source, main

SRC = Path("src/tradeassist/domain/example.py")


@pytest.mark.parametrize(
    "code",
    [
        "from datetime import datetime\ndatetime.now()\n",
        "from datetime import UTC, datetime\ndatetime.now(UTC)\n",
        "import datetime\ndatetime.datetime.now()\n",
        "from datetime import date\ndate.today()\n",
        "import time\ntime.time()\n",
        "import time\ntime.monotonic_ns()\n",
    ],
)
def test_wall_clock_calls_flagged(code: str) -> None:
    assert check_source(code, SRC)


def test_clock_module_exempt() -> None:
    assert not check_source("import time\ntime.time_ns()\n", Path("src/tradeassist/core/clock.py"))


@pytest.mark.parametrize(
    "code",
    ["x = OrderType.MARKET\n", "place(order_type='MARKET')\n", "place(orderType='market')\n"],
)
def test_market_orders_flagged(code: str) -> None:
    assert check_source(code, SRC)


def test_limit_orders_pass() -> None:
    assert not check_source("place(order_type='LIMIT')\n", SRC)


def test_repository_source_is_clean() -> None:
    assert main(["src"]) == 0
