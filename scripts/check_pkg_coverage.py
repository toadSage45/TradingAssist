"""Per-package coverage gate (Phase 0.14). Reads coverage.py JSON (``--cov-report=json``).

Thresholds use coverage.py's combined line+branch percentage (``--cov-branch``). A package
with no measured files yet (e.g. ``domain.risk`` before Phase 5) is reported and skipped.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RULES: tuple[tuple[str, float], ...] = (
    ("domain/risk", 95.0),
    ("domain/orders.py", 95.0),
    ("domain/money.py", 95.0),
    ("core/clock.py", 95.0),
    ("adapters/", 85.0),
    ("infrastructure/db/", 85.0),
    ("infrastructure/instruments/", 85.0),
)
OVERALL = 80.0
PREFIX = "src/tradeassist/"


def _pct(covered: int, total: int) -> float:
    return 100.0 if total == 0 else 100.0 * covered / total


def evaluate(report: dict[str, object]) -> list[str]:
    files = report["files"]
    assert isinstance(files, dict)
    failures: list[str] = []
    for prefix, minimum in RULES:
        covered = total = 0
        for name, data in files.items():
            if not name.replace("\\", "/").startswith(PREFIX + prefix):
                continue
            summary = data["summary"]
            covered += summary["covered_lines"] + summary.get("covered_branches", 0)
            total += summary["num_statements"] + summary.get("num_branches", 0)
        if total == 0:
            print(f"  skip {prefix:<32} (no files yet)")
            continue
        pct = _pct(covered, total)
        status = "ok  " if pct >= minimum else "FAIL"
        print(f"  {status} {prefix:<32} {pct:6.2f}% (min {minimum:.0f}%)")
        if pct < minimum:
            failures.append(prefix)
    totals = report["totals"]
    assert isinstance(totals, dict)
    overall = float(totals["percent_covered"])
    status = "ok  " if overall >= OVERALL else "FAIL"
    print(f"  {status} {'overall':<32} {overall:6.2f}% (min {OVERALL:.0f}%)")
    if overall < OVERALL:
        failures.append("overall")
    return failures


def main(argv: list[str]) -> int:
    path = Path(argv[1] if len(argv) > 1 else "coverage.json")
    failures = evaluate(json.loads(path.read_text(encoding="utf-8")))
    if failures:
        print(f"coverage below threshold: {', '.join(failures)}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
