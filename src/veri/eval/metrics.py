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


def memoized(scanner: Callable[[str], list[Detection]] = scan) -> Callable[[str], list[Detection]]:
    cache: dict[str, list[Detection]] = {}

    def run(text: str) -> list[Detection]:
        if text not in cache:
            cache[text] = scanner(text)
        return cache[text]

    return run


def slice_reports(
    samples: list[Sample],
    attribute: str,
    scanner: Callable[[str], list[Detection]] = scan,
) -> dict[str, Report]:
    """Report per value of a Sample attribute (domain, length_bucket); rows without it are skipped."""
    groups: dict[str, list[Sample]] = {}
    for s in samples:
        value = getattr(s, attribute)
        if value is not None:
            groups.setdefault(value, []).append(s)
    return {value: evaluate(rows, scanner) for value, rows in sorted(groups.items())}


def fpr_by_tag(
    samples: list[Sample], scanner: Callable[[str], list[Detection]] = scan
) -> dict[str, tuple[int, int]]:
    """Per tag on hard-negative rows: (rows with a detection, rows)."""
    out: dict[str, list[int]] = {}
    for s in samples:
        if "hard_negative" not in s.tags:
            continue
        hit = 1 if scanner(s.text) else 0
        for tag in s.tags:
            if tag == "hard_negative":
                continue
            entry = out.setdefault(tag, [0, 0])
            entry[0] += hit
            entry[1] += 1
    return {tag: (v[0], v[1]) for tag, v in sorted(out.items())}
