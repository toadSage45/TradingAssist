"""Fail-closed AST guardrails (Phase 0.1).

1. No wall-clock reads outside ``src/tradeassist/core/clock.py``: ``datetime.now``,
   ``datetime.utcnow``, ``datetime.today``, ``date.today``, ``time.time``, ``time.time_ns``,
   ``time.monotonic``, ``time.monotonic_ns`` (any spelling, including ``datetime.now(UTC)``,
   which ruff's DTZ rules allow).
2. No MARKET order types anywhere (NSE/MSD/67753): ``*.MARKET`` attributes and
   ``order_type="MARKET"`` / ``orderType="MARKET"`` keyword literals.

Usage: ``python scripts/ast_guardrails.py [paths...]`` (default: ``src``). Exit 1 on findings.
"""

from __future__ import annotations

import ast
import sys
from pathlib import Path

CLOCK_ALLOWLIST = frozenset({Path("src/tradeassist/core/clock.py")})
BANNED_CALLS = frozenset(
    {
        ("datetime", "now"),
        ("datetime", "utcnow"),
        ("datetime", "today"),
        ("date", "today"),
        ("time", "time"),
        ("time", "time_ns"),
        ("time", "monotonic"),
        ("time", "monotonic_ns"),
    }
)
ORDER_TYPE_KWARGS = frozenset({"order_type", "orderType"})


def _dotted(node: ast.expr) -> list[str]:
    parts: list[str] = []
    current: ast.expr = node
    while isinstance(current, ast.Attribute):
        parts.append(current.attr)
        current = current.value
    if isinstance(current, ast.Name):
        parts.append(current.id)
    return list(reversed(parts))


def check_source(source: str, rel_path: Path) -> list[str]:
    errors: list[str] = []
    tree = ast.parse(source, filename=str(rel_path))
    clock_exempt = rel_path in CLOCK_ALLOWLIST
    for node in ast.walk(tree):
        if not clock_exempt and isinstance(node, ast.Call):
            dotted = _dotted(node.func)
            if len(dotted) >= 2 and (dotted[-2], dotted[-1]) in BANNED_CALLS:
                errors.append(
                    f"{rel_path}:{node.lineno}: wall-clock call {'.'.join(dotted)}() is banned; "
                    "inject a Clock"
                )
        if isinstance(node, ast.Attribute) and node.attr == "MARKET":
            errors.append(f"{rel_path}:{node.lineno}: MARKET order type is banned (NSE/MSD/67753)")
        if (
            isinstance(node, ast.keyword)
            and node.arg in ORDER_TYPE_KWARGS
            and isinstance(node.value, ast.Constant)
            and str(node.value.value).upper() == "MARKET"
        ):
            errors.append(f"{rel_path}:{node.lineno}: order_type='MARKET' is banned; use LIMIT")
    return errors


def _iter_targets(args: list[str]) -> list[Path]:
    targets: list[Path] = []
    for raw in args:
        path = Path(raw)
        targets.extend(sorted(path.rglob("*.py")) if path.is_dir() else [path])
    return targets


def main(argv: list[str]) -> int:
    root = Path.cwd().resolve()
    errors: list[str] = []
    for target in _iter_targets(argv or ["src"]):
        resolved = target.resolve()
        rel = resolved.relative_to(root) if resolved.is_relative_to(root) else target
        errors.extend(check_source(target.read_text(encoding="utf-8"), rel))
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
