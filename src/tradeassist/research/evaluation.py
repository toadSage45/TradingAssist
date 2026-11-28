"""Evaluation metrics for the Phase 1 gate (pure Python; no ranx/scikit-learn needed).

* Retrieval gold set: Recall@k (primary, k=5), Recall@10, MRR@10.
* Classification gold set: veto recall (gate: >= 0.95), veto precision, macro-F1 over
  categories.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

VETO_RECALL_GATE = 0.95


def recall_at_k(
    ranked: Mapping[str, Sequence[str]], qrels: Mapping[str, set[str]], k: int
) -> float:
    scores = [
        len(set(ranked.get(q, [])[:k]) & relevant) / len(relevant)
        for q, relevant in qrels.items()
        if relevant
    ]
    return sum(scores) / len(scores) if scores else 0.0


def mrr_at_k(
    ranked: Mapping[str, Sequence[str]], qrels: Mapping[str, set[str]], k: int = 10
) -> float:
    total = 0.0
    for q, relevant in qrels.items():
        for rank, doc in enumerate(ranked.get(q, [])[:k], start=1):
            if doc in relevant:
                total += 1.0 / rank
                break
    return total / len(qrels) if qrels else 0.0


@dataclass(frozen=True, slots=True)
class VetoReport:
    true_positive: int
    false_negative: int
    false_positive: int
    missed: tuple[str, ...]  # ids of vetoes the system did not catch

    @property
    def recall(self) -> float:
        denom = self.true_positive + self.false_negative
        return self.true_positive / denom if denom else 1.0

    @property
    def precision(self) -> float:
        denom = self.true_positive + self.false_positive
        return self.true_positive / denom if denom else 1.0

    @property
    def passes_gate(self) -> bool:
        return self.recall >= VETO_RECALL_GATE


def veto_report(gold: Mapping[str, bool], predicted: Mapping[str, bool]) -> VetoReport:
    tp = fn = fp = 0
    missed = []
    for key, truth in gold.items():
        guess = predicted.get(key, False)
        if truth and guess:
            tp += 1
        elif truth:
            fn += 1
            missed.append(key)
        elif guess:
            fp += 1
    return VetoReport(tp, fn, fp, tuple(sorted(missed)))


def macro_f1(gold: Mapping[str, str], predicted: Mapping[str, str]) -> float:
    labels = sorted(set(gold.values()))
    f1s = []
    for label in labels:
        tp = sum(1 for k, v in gold.items() if v == label and predicted.get(k) == label)
        fp = sum(1 for k, v in predicted.items() if v == label and gold.get(k) != label)
        fn = sum(1 for k, v in gold.items() if v == label and predicted.get(k) != label)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1s.append(2 * precision * recall / (precision + recall) if precision + recall else 0.0)
    return sum(f1s) / len(f1s) if f1s else 0.0
