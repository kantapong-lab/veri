"""Exact-match span metrics per type, plus hard-negative false-positive rate."""
from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from veri.detectors import scan
from veri.detectors.types import Detection, DetectionType

from .benchmark import Sample


@dataclass(frozen=True)
class TypeScore:
    type: str
    tp: int
    fp: int
    fn: int

    @property
    def precision(self) -> float:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else 0.0

    @property
    def recall(self) -> float:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0

    @property
    def labels(self) -> int:
        return self.tp + self.fn


@dataclass(frozen=True)
class Report:
    per_type: list[TypeScore]
    micro: TypeScore
    hard_negative_rows: int
    hard_negative_hits: int
    verified: int
    total: int

    @property
    def fpr(self) -> float:
        return self.hard_negative_hits / self.hard_negative_rows if self.hard_negative_rows else 0.0


def evaluate(
    samples: list[Sample], scanner: Callable[[str], list[Detection]] = scan
) -> Report:
    tp: Counter[str] = Counter()
    fp: Counter[str] = Counter()
    fn: Counter[str] = Counter()
    hn_rows = hn_hits = 0
    for s in samples:
        found = scanner(s.text)
        pred = {(d.type.value, d.start, d.end) for d in found}
        gold = {(lab.type, lab.start, lab.end) for lab in s.labels}
        for key in pred & gold:
            tp[key[0]] += 1
        for key in pred - gold:
            fp[key[0]] += 1
        for key in gold - pred:
            fn[key[0]] += 1
        if "hard_negative" in s.tags:
            hn_rows += 1
            if found:
                hn_hits += 1
    per_type = [
        TypeScore(t.value, tp[t.value], fp[t.value], fn[t.value]) for t in DetectionType
    ]
    micro = TypeScore("MICRO", sum(tp.values()), sum(fp.values()), sum(fn.values()))
    return Report(
        per_type, micro, hn_rows, hn_hits, sum(1 for s in samples if s.verified), len(samples)
    )
