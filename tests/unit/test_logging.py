from __future__ import annotations

import io
import logging
from datetime import datetime

import orjson
import pytest
import structlog

from tradeassist.core.clock import IST, SimClock
from tradeassist.core.logging import REDACTED, configure_logging, scrub


@pytest.mark.parametrize(
    ("raw", "leak"),
    [
        ("auth Bearer abc.def-123", "abc.def-123"),
        ("key sk-ant-api03-XYZ_123", "sk-ant-api03-XYZ_123"),
        ("jwt eyJhbGciOi.eyJzdWIiOi.SflKxwRJSM", "eyJhbGciOi.eyJzdWIiOi.SflKxwRJSM"),
        ("wss://feed.dhan.co/?token=eyJabc&x=1", "eyJabc"),
        ("postgresql://user:hunter2@db:5432/x", "hunter2"),
    ],
)
def test_value_patterns_redacted(raw: str, leak: str) -> None:
    assert leak not in scrub(raw)


def test_nested_keys_redacted() -> None:
    data = {"order": {"qty": 5, "api_key": "k"}, "headers": [{"Authorization": "x"}]}
    assert scrub(data) == {
        "order": {"qty": 5, "api_key": REDACTED},
        "headers": [{"Authorization": REDACTED}],
    }


def test_json_output_with_ist_timestamp_and_redaction() -> None:
    clock = SimClock(datetime(2026, 12, 7, 9, 15, 0, 123000, tzinfo=IST))
    out = io.StringIO()
    listener = configure_logging(clock, stream=out)
    try:
        structlog.get_logger("test").info("order_sent", symbol="INFY", access_token="secret-tok")
    finally:
        listener.stop()
        logging.getLogger().handlers.clear()
    record = orjson.loads(out.getvalue().strip().splitlines()[-1])
    assert record["event"] == "order_sent"
    assert record["symbol"] == "INFY"
    assert record["access_token"] == REDACTED
    assert record["ts"] == "2026-12-07T09:15:00.123+05:30"
    assert "secret-tok" not in out.getvalue()
