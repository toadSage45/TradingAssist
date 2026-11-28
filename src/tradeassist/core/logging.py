"""Structured JSON logging (Phase 0.11).

* IST ISO timestamps plus ``ts_ns`` from the injected Clock (deterministic in replays).
* Secret redaction by key name and by value pattern (bearer tokens, JWTs, Anthropic keys,
  ``?token=`` query strings), applied recursively before rendering.
* Non-blocking: records go through a bounded ``QueueHandler`` to a background listener, so
  slow stdout/file I/O never stalls the event loop.
"""

from __future__ import annotations

import logging
import logging.handlers
import queue
import re
import sys
from collections.abc import MutableMapping
from typing import Any, TextIO

import orjson
import structlog

from tradeassist.core.clock import IST, Clock

REDACTED = "[REDACTED]"
_SENSITIVE_KEY = re.compile(
    r"(token|secret|password|passwd|api[_-]?key|totp|\bpin\b|authorization|cookie|"
    r"private[_-]?key|dsn)",
    re.IGNORECASE,
)
_SENSITIVE_VALUE = re.compile(
    r"(sk-ant-[A-Za-z0-9_\-]+"
    r"|Bearer\s+[A-Za-z0-9._\-]+"
    r"|eyJ[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+\.[A-Za-z0-9_\-]+"
    r"|(?<=[?&])(?:token|api_key|access_token|apikey)=[^&\s]+"
    r"|(?<=://)[^/\s:@]+:[^/\s@]+(?=@))",
    re.IGNORECASE,
)


def scrub(value: Any) -> Any:
    """Recursively redact secrets in dicts, lists, tuples and strings."""
    if isinstance(value, dict):
        return {
            k: REDACTED if _SENSITIVE_KEY.search(str(k)) else scrub(v) for k, v in value.items()
        }
    if isinstance(value, list | tuple):
        return type(value)(scrub(v) for v in value)
    if isinstance(value, str):
        return _SENSITIVE_VALUE.sub(REDACTED, value)
    return value


def redact_processor(
    _logger: object, _method: str, event_dict: MutableMapping[str, Any]
) -> MutableMapping[str, Any]:
    for key in list(event_dict):
        event_dict[key] = REDACTED if _SENSITIVE_KEY.search(key) else scrub(event_dict[key])
    return event_dict


def _render(obj: object, **_: object) -> str:
    return orjson.dumps(obj, default=str).decode("utf-8")


def configure_logging(
    clock: Clock, level: str = "INFO", stream: TextIO | None = None
) -> logging.handlers.QueueListener:
    """Configure stdlib + structlog. Returns the started listener; call ``.stop()`` on exit."""

    def timestamper(
        _logger: object, _method: str, event_dict: MutableMapping[str, Any]
    ) -> MutableMapping[str, Any]:
        event_dict["ts"] = clock.now_utc().astimezone(IST).isoformat(timespec="milliseconds")
        event_dict["ts_ns"] = clock.timestamp_ns()
        return event_dict

    records: queue.Queue[logging.LogRecord] = queue.Queue(maxsize=10_000)
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    listener = logging.handlers.QueueListener(records, handler, respect_handler_level=True)
    listener.start()

    root = logging.getLogger()
    root.handlers.clear()
    root.setLevel(level.upper())
    root.addHandler(logging.handlers.QueueHandler(records))

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.stdlib.add_log_level,
            structlog.stdlib.add_logger_name,
            timestamper,
            structlog.processors.format_exc_info,
            redact_processor,
            structlog.processors.JSONRenderer(serializer=_render),
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=False,
    )
    return listener
