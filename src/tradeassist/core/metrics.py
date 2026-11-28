"""Prometheus metrics (Phase 0.11). Exposed by the API process at ``/metrics``.

Labels stay low-cardinality (no symbol/order ids); per-symbol detail goes to logs.
"""

from __future__ import annotations

from prometheus_client import CollectorRegistry, Counter, Gauge, Histogram

REGISTRY = CollectorRegistry(auto_describe=True)

HALTED = Gauge("tradeassist_halted", "1 when trading is halted", registry=REGISTRY)
EVENT_LOOP_LAG = Gauge(
    "tradeassist_event_loop_lag_seconds", "Measured event-loop lag", registry=REGISTRY
)
WS_LAST_TICK_AGE = Gauge(
    "tradeassist_ws_last_tick_age_seconds", "Seconds since the last market tick", registry=REGISTRY
)
ORDERS_PER_SECOND = Gauge(
    "tradeassist_orders_per_second_current", "Orders sent in the last second", registry=REGISTRY
)
DAILY_PNL_PAISE = Gauge(
    "tradeassist_daily_pnl_paise", "Net intraday P&L after charges", registry=REGISTRY
)
BUS_QUEUE_DEPTH = Gauge(
    "tradeassist_bus_queue_depth", "Event-bus queue depth", ["priority"], registry=REGISTRY
)
BUS_DROPPED = Counter(
    "tradeassist_bus_dropped_total",
    "Events dropped by overflow policy",
    ["priority"],
    registry=REGISTRY,
)
HANDLER_ERRORS = Counter(
    "tradeassist_handler_errors_total", "Event handler failures", registry=REGISTRY
)
TICK_TO_SIGNAL = Histogram(
    "tradeassist_tick_to_signal_seconds",
    "Latency from tick receipt to signal decision",
    buckets=(0.0005, 0.001, 0.0025, 0.005, 0.01, 0.025, 0.05, 0.1),
    registry=REGISTRY,
)
BROKER_ORDER_RTT = Histogram(
    "tradeassist_broker_order_rtt_seconds",
    "Broker order request round-trip time",
    buckets=(0.01, 0.025, 0.05, 0.075, 0.1, 0.15, 0.25, 0.5, 1.0, 2.5, 5.0),
    registry=REGISTRY,
)
