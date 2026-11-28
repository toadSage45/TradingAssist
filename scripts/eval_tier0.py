"""Score Tier 0 against a labelled gold set (delegation D02 output).

Usage: uv run python scripts/eval_tier0.py d02_sample.csv d02_labels.csv
Exit 1 if veto recall is below the 95 % gate. Prints every missed veto for tuning.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path

from tradeassist.domain.tier0 import classify_filing
from tradeassist.research.evaluation import macro_f1, veto_report


def main(sample: Path, labels: Path) -> int:
    with sample.open(encoding="utf-8") as fh:
        rows = {r["seq"]: r for r in csv.DictReader(fh)}
    with labels.open(encoding="utf-8") as fh:
        gold = {r["seq"]: r for r in csv.DictReader(fh)}
    predicted_veto: dict[str, bool] = {}
    predicted_cat: dict[str, str] = {}
    for seq, row in rows.items():
        verdict = classify_filing(row.get("subject") or None, row.get("description") or "")
        predicted_veto[seq] = verdict.veto
        predicted_cat[seq] = verdict.category.value
    common = sorted(set(rows) & set(gold))
    report = veto_report(
        {k: gold[k]["veto"].strip().upper() == "YES" for k in common},
        {k: predicted_veto[k] for k in common},
    )
    f1 = macro_f1(
        {k: gold[k]["category"].strip() for k in common}, {k: predicted_cat[k] for k in common}
    )
    print(
        f"rows={len(common)} veto_recall={report.recall:.3f} veto_precision={report.precision:.3f}"
    )
    print(f"category_macro_f1={f1:.3f} gate={'PASS' if report.passes_gate else 'FAIL'}")
    for seq in report.missed:
        row = rows[seq]
        print(f"  MISSED {seq}: {row.get('subject')} :: {row.get('description', '')[:120]}")
    return 0 if report.passes_gate else 1


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1]), Path(sys.argv[2])))
