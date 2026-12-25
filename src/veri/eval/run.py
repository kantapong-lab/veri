"""veri-eval: score the detectors on the benchmark.

Exit codes: 0 pass, 1 threshold failed, 2 benchmark invalid or unreadable,
3 --require-verified set and some row is unverified.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from veri.detectors.types import DetectionType

from .benchmark import OPTIONAL_TYPES, BenchmarkError, check_holdout_floors, load
from .metrics import Report, evaluate, fpr_by_tag, memoized, slice_reports

DEFAULT_DATASET = "data/regression_unit.jsonl"


def _default_path() -> str:
    cwd = Path(DEFAULT_DATASET)
    if cwd.exists():
        return str(cwd)
    return str(Path(__file__).resolve().parents[3] / DEFAULT_DATASET)


def format_report(report: Report) -> str:
    lines = [f"{'type':<14}{'TP':>5}{'FP':>5}{'FN':>5}{'precision':>11}{'recall':>9}{'F1':>8}"]
    for s in [*report.per_type, report.micro]:
        lines.append(
            f"{s.type:<14}{s.tp:>5}{s.fp:>5}{s.fn:>5}{s.precision:>11.3f}{s.recall:>9.3f}{s.f1:>8.3f}"
        )
    lines.append(
        f"hard-negative FPR: {report.fpr:.3f} "
        f"({report.hard_negative_hits}/{report.hard_negative_rows} rows with a detection)"
    )
    lines.append(f"verified: {report.verified}/{report.total}")
    return "\n".join(lines)


def format_slices(samples, scanner) -> str:
    types = [t.value for t in DetectionType]
    lines: list[str] = []
    for attribute in ("domain", "length_bucket"):
        reports = slice_reports(samples, attribute, scanner)
        if not reports:
            continue
        lines.append("")
        lines.append(f"F1 per type by {attribute} (- = no labels and no detections)")
        lines.append(f"{attribute:<16}{'rows':>6}" + "".join(f"{t:>14}" for t in types))
        for value, report in reports.items():
            rows = sum(1 for s in samples if getattr(s, attribute) == value)
            cells = []
            for score in report.per_type:
                empty = score.tp + score.fp + score.fn == 0
                cells.append(f"{'-' if empty else format(score.f1, '.3f'):>14}")
            lines.append(f"{value:<16}{rows:>6}" + "".join(cells))
    by_tag = fpr_by_tag(samples, scanner)
    if by_tag:
        lines.append("")
        lines.append("hard-negative FPR per tag")
        for tag, (hits, rows) in by_tag.items():
            lines.append(f"{tag:<30}{hits:>4}/{rows:<4}{hits / rows:>8.3f}")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="veri-eval")
    ap.add_argument("--dataset", "--benchmark", dest="dataset", default=None)
    ap.add_argument("--min-f1", type=float, default=0.92)
    ap.add_argument("--max-fpr", type=float, default=0.03)
    ap.add_argument("--require-verified", action="store_true")
    args = ap.parse_args(argv)

    path = args.dataset or _default_path()
    try:
        samples = load(path)
    except BenchmarkError as exc:
        print(f"benchmark invalid: {exc}", file=sys.stderr)
        return 2
    if not samples:
        print("benchmark invalid: no rows", file=sys.stderr)
        return 2

    scanner = memoized()
    report = evaluate(samples, scanner)
    print(format_report(report))
    slices = format_slices(samples, scanner)
    if slices:
        print(slices)
    if any(s.domain for s in samples):
        problems = check_holdout_floors(samples)
        print("holdout composition: " + ("ok" if not problems else "; ".join(problems)))
    unverified = report.total - report.verified

    if args.require_verified and unverified:
        print(f"FAIL: --require-verified set but {unverified} row(s) are unverified")
        return 3

    failures: list[str] = []
    for s in report.per_type:
        if s.type in OPTIONAL_TYPES and s.labels == 0 and s.fp == 0:
            continue
        if s.labels == 0:
            failures.append(f"{s.type}: no labels in the benchmark, cannot be measured")
        elif s.f1 < args.min_f1:
            failures.append(f"{s.type}: F1 {s.f1:.3f} < {args.min_f1}")
    if report.fpr >= args.max_fpr:
        failures.append(f"hard-negative FPR {report.fpr:.3f} >= {args.max_fpr}")
    if failures:
        print("FAIL:\n  " + "\n  ".join(failures))
        return 1

    if unverified:
        print(f"PASS. DoD-eligible: no ({unverified} unverified)")
    else:
        print("PASS. DoD-eligible: yes (all rows verified)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
