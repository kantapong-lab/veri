"""Load and validate the benchmark JSONL; check composition floors."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from veri.detectors.types import DetectionType

TAGS = {"messy_spaces", "messy_thai_digits", "messy_typo", "messy_mixed_script", "hard_negative"}
LANGS = {"th", "en", "mixed"}
REQUIRED = {"id", "text", "lang", "labels", "source", "verified"}
ALLOWED = REQUIRED | {"tags"}
MAX_TEXT = 2000
_ID = re.compile(r"^b-\d{4}$")
_TYPES = {t.value for t in DetectionType}

# Composition floors (contract/schemas.md)
EXPECTED_ROWS = 500
MIN_SPANS_PER_TYPE = 30
MIN_HARD_NEGATIVES = 100
MIN_PER_FAMILY = 10
MIN_PER_MESSY_TAG = 20
FAMILY_TAGS = (
    "hn_id_bad_checksum",
    "hn_luhn_fail",
    "hn_bank_no_keyword",
    "hn_at_no_address",
    "hn_phone_embedded",
    "hn_key_near_miss",
)


class BenchmarkError(ValueError):
    pass


@dataclass(frozen=True)
class Label:
    type: str
    start: int
    end: int


@dataclass(frozen=True)
class Sample:
    id: str
    text: str
    lang: str
    labels: list[Label]
    source: str
    verified: bool
    tags: list[str] = field(default_factory=list)


def _parse(obj: object, line_no: int) -> Sample:
    def bad(msg: str) -> BenchmarkError:
        return BenchmarkError(f"line {line_no}: {msg}")

    if not isinstance(obj, dict):
        raise bad("not an object")
    keys = set(obj)
    if not REQUIRED <= keys:
        raise bad(f"missing field(s): {sorted(REQUIRED - keys)}")
    if keys - ALLOWED:
        raise bad(f"extra field(s): {sorted(keys - ALLOWED)}")
    sid, text = obj["id"], obj["text"]
    if not isinstance(sid, str) or not _ID.match(sid):
        raise bad("id must match b-NNNN")
    if not isinstance(text, str) or not text or len(text) > MAX_TEXT:
        raise bad(f"text must be 1..{MAX_TEXT} characters")
    if obj["lang"] not in LANGS:
        raise bad("lang must be th, en or mixed")
    if not isinstance(obj["source"], str) or not obj["source"]:
        raise bad("source must be a non-empty string")
    if not isinstance(obj["verified"], bool):
        raise bad("verified must be a boolean")
    tags = obj.get("tags", [])
    if not isinstance(tags, list) or any(t not in TAGS and not _family_ok(t) for t in tags):
        raise bad("unknown tag")
    if not isinstance(obj["labels"], list):
        raise bad("labels must be an array")
    labels: list[Label] = []
    for raw in obj["labels"]:
        if not isinstance(raw, dict) or set(raw) != {"type", "start", "end"}:
            raise bad("label must be {type,start,end}")
        t, s, e = raw["type"], raw["start"], raw["end"]
        if t not in _TYPES:
            raise bad(f"unknown label type {t!r}")
        if (
            not isinstance(s, int)
            or not isinstance(e, int)
            or isinstance(s, bool)
            or isinstance(e, bool)
            or not 0 <= s < e <= len(text)
        ):
            raise bad("label offsets out of range or empty slice")
        labels.append(Label(t, s, e))
    ordered = sorted(labels, key=lambda lab: lab.start)
    for a, b in zip(ordered, ordered[1:]):
        if b.start < a.end:
            raise bad("labels overlap")
    if "hard_negative" in tags and labels:
        raise bad("hard_negative row must have no labels")
    return Sample(sid, text, obj["lang"], ordered, obj["source"], obj["verified"], list(tags))


def _family_ok(tag: object) -> bool:
    return tag in FAMILY_TAGS


def load(path: str | Path) -> list[Sample]:
    p = Path(path)
    try:
        raw = p.read_text(encoding="utf-8")
    except OSError as exc:
        raise BenchmarkError(f"cannot read {p}: {exc.strerror}") from exc
    samples: list[Sample] = []
    seen: set[str] = set()
    for n, line in enumerate(raw.split("\n"), start=1):
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise BenchmarkError(f"line {n}: bad JSON ({exc.msg})") from exc
        sample = _parse(obj, n)
        if sample.id in seen:
            raise BenchmarkError(f"line {n}: duplicate id {sample.id}")
        seen.add(sample.id)
        samples.append(sample)
    return samples


def composition(samples: list[Sample]) -> dict[str, object]:
    spans = Counter(lab.type for s in samples for lab in s.labels)
    tags = Counter(t for s in samples for t in s.tags)
    return {"rows": len(samples), "spans": spans, "tags": tags}


def check_floors(samples: list[Sample], expected_rows: int | None = EXPECTED_ROWS) -> list[str]:
    """Return a list of floor violations (empty when the composition is acceptable)."""
    comp = composition(samples)
    problems: list[str] = []
    if expected_rows is not None and comp["rows"] != expected_rows:
        problems.append(f"rows {comp['rows']} != {expected_rows}")
    for t in sorted(_TYPES):
        if comp["spans"][t] < MIN_SPANS_PER_TYPE:  # type: ignore[index]
            problems.append(f"{t} spans {comp['spans'][t]} < {MIN_SPANS_PER_TYPE}")  # type: ignore[index]
    tags = comp["tags"]
    if tags["hard_negative"] < MIN_HARD_NEGATIVES:  # type: ignore[index]
        problems.append(f"hard_negative rows {tags['hard_negative']} < {MIN_HARD_NEGATIVES}")  # type: ignore[index]
    for fam in FAMILY_TAGS:
        if tags[fam] < MIN_PER_FAMILY:  # type: ignore[index]
            problems.append(f"{fam} rows {tags[fam]} < {MIN_PER_FAMILY}")  # type: ignore[index]
    for tag in sorted(t for t in TAGS if t.startswith("messy_")):
        if tags[tag] < MIN_PER_MESSY_TAG:  # type: ignore[index]
            problems.append(f"{tag} rows {tags[tag]} < {MIN_PER_MESSY_TAG}")  # type: ignore[index]
    return problems
