"""Read the host clock offset from chrony (``chronyc tracking``)."""

from __future__ import annotations

import asyncio
import shutil

from tradeassist.core.watchdog import parse_chrony_tracking


async def read_chrony_offset(timeout_s: float = 5.0) -> float | None:
    """Offset in seconds, or ``None`` if chrony is missing/unreadable (caller fails closed)."""
    binary = shutil.which("chronyc")
    if binary is None:
        return None
    proc = await asyncio.create_subprocess_exec(
        binary, "tracking", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL
    )
    try:
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout_s)
    except TimeoutError:
        proc.kill()
        return None
    if proc.returncode != 0:
        return None
    return parse_chrony_tracking(stdout.decode("utf-8", errors="replace"))
