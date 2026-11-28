from __future__ import annotations

from pathlib import Path

from scripts.eval_tier0 import main as eval_tier0

from tradeassist.research.evaluation import macro_f1, mrr_at_k, recall_at_k, veto_report


def test_retrieval_metrics() -> None:
    ranked = {"q1": ["a", "b", "c"], "q2": ["x", "y", "z"]}
    qrels = {"q1": {"b"}, "q2": {"q"}}
    assert recall_at_k(ranked, qrels, 5) == 0.5
    assert recall_at_k(ranked, qrels, 1) == 0.0
    assert mrr_at_k(ranked, qrels) == 0.25


def test_veto_report_and_f1() -> None:
    report = veto_report({"1": True, "2": True, "3": False}, {"1": True, "3": True})
    assert (report.recall, report.precision, report.missed) == (0.5, 0.5, ("2",))
    assert not report.passes_gate
    assert macro_f1({"1": "A", "2": "B"}, {"1": "A", "2": "B"}) == 1.0


def test_eval_script(tmp_path: Path) -> None:
    sample = tmp_path / "s.csv"
    labels = tmp_path / "l.csv"
    sample.write_text(
        "seq,source,symbol,company,subject,description,link,published_at\n"
        "1,NSE_ANN,AAA,A,Resignation,Resignation of Chief Financial Officer,x,t\n"
        "2,NSE_ANN,BBB,B,Trading Window,Closure of trading window,x,t\n"
    )
    labels.write_text(
        "seq,category,veto,direction,confidence,note\n"
        "1,KMP_RESIGNATION,YES,NEGATIVE,HIGH,\n2,ROUTINE,NO,NEUTRAL,HIGH,\n"
    )
    assert eval_tier0(sample, labels) == 0
