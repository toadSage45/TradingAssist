"""Minimal stdlib HTTP endpoint for liveness, readiness and Prometheus metrics.

* ``/healthz``: 200 while the event loop can answer (the systemd timer and the container
  healthcheck probe it every 15 s).
* ``/readyz``: 200 only when the halt latch allows trading.
* ``/metrics``: Prometheus text format.

The FastAPI control plane (Phase 5) replaces this; it stays as the dependency-free probe.
"""

from __future__ import annotations

import asyncio

from prometheus_client import CONTENT_TYPE_LATEST, generate_latest

from tradeassist.core import metrics
from tradeassist.core.halt import HaltLatch

_MAX_REQUEST_LINE = 2048


def _response(status: str, body: bytes, content_type: str = "text/plain; charset=utf-8") -> bytes:
    head = (
        f"HTTP/1.1 {status}\r\nContent-Type: {content_type}\r\n"
        f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
    )
    return head.encode("ascii") + body


async def handle_path(path: str, latch: HaltLatch) -> bytes:
    if path == "/healthz":
        return _response("200 OK", b"ok\n")
    if path == "/readyz":
        check = await latch.check()
        metrics.HALTED.set(1 if check.halted else 0)
        if not check.halted:
            return _response("200 OK", b"ready\n")
        return _response(
            "503 Service Unavailable", ("halted: " + ", ".join(check.reasons) + "\n").encode()
        )
    if path == "/metrics":
        return _response("200 OK", generate_latest(metrics.REGISTRY), CONTENT_TYPE_LATEST)
    return _response("404 Not Found", b"not found\n")


async def start_health_server(latch: HaltLatch, host: str, port: int) -> asyncio.Server:
    async def on_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            line = await reader.readline()
            parts = line[:_MAX_REQUEST_LINE].decode("latin-1").split()
            if len(parts) >= 2 and parts[0] == "GET":
                payload = await handle_path(parts[1].split("?", 1)[0], latch)
            else:
                payload = _response("405 Method Not Allowed", b"GET only\n")
            writer.write(payload)
            await writer.drain()
        finally:
            writer.close()

    return await asyncio.start_server(on_client, host, port)
