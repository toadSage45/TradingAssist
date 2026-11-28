"""Time-ordered identifiers (UUIDv7, RFC 9562) derived from the injected Clock."""

from __future__ import annotations

import os
import uuid
from collections.abc import Callable

from tradeassist.core.clock import Clock


def new_uuid7(clock: Clock, random_bytes: Callable[[int], bytes] = os.urandom) -> uuid.UUID:
    """UUIDv7: 48-bit Unix milliseconds from ``clock`` + 74 random bits."""
    unix_ms = clock.timestamp_ns() // 1_000_000
    if not 0 <= unix_ms < (1 << 48):
        raise ValueError("timestamp out of UUIDv7 range")
    rand = int.from_bytes(random_bytes(10), "big")
    rand_a = (rand >> 62) & 0xFFF  # 12 bits
    rand_b = rand & ((1 << 62) - 1)  # 62 bits
    value = (unix_ms << 80) | (0x7 << 76) | (rand_a << 64) | (0b10 << 62) | rand_b
    return uuid.UUID(int=value)
