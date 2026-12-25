"""Load and validate the benchmark JSONL; check composition floors."""
from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import NamedTuple

from veri.detectors.types import DetectionType

LANGS = {"th", "en", "mixed"}
REQUIRED = {"id", "text", "lang", "labels", "source", "verified"}
HOLDOUT_FIELDS = {"domain", "length_bucket", "difficulty", "verified_by", "split"}
ALLOWED = REQUIRED | {"tags"}
KINDS = {"positive", "multi", "hard_negative", "clean"}
ALLOWED_HOLDOUT = ALLOWED | HOLDOUT_FIELDS | {"kind"}
MAX_TEXT = 2000
MAX_TEXT_HOLDOUT = 10000
DOMAINS = {"finance_chat", "line_cs", "hr_email", "dev_support", "rag_contract", "medical_legal"}
DIFFICULTIES = {"clean", "messy_real"}
LENGTH_BUCKETS = {"short", "medium", "long"}
SHORT_BELOW = 300
LONG_FROM = 1500
_ID = re.compile(r"^[bh]-\d{4}$")
_TYPES = {t.value for t in DetectionType}
# The legacy benchmark has no required label counts for these types.
OPTIONAL_TYPES = {
    DetectionType.PERSON_NAME.value, DetectionType.INTERNAL_HOST.value, DetectionType.PRIVATE_IP.value,
    DetectionType.FIREWALL_POLICY.value, DetectionType.SECURITY_FINDING.value,
}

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
HOLDOUT_HARD_NEGATIVE_TAGS = (
    "tracking_number",
    "order_id",
    "barcode13",
    "invalid_id_checksum_context",
    "invalid_luhn_16",
    "price_or_date",
    "version_or_time",
    "placeholder_secret",
    "public_key",
    "url_no_password",
    "git_ssh_url",
    "handle_not_email",
    "product_code_plate_like",
)
HOLDOUT_POSITIVE_TAGS = (
    "messy_spaces",
    "thai_digits",
    "glued",
    "typo_keyword",
    "bank_short_name",
    "multi_entity",
    "long_context",
    "mixed_script",
    "none",
)
HOLDOUT_TAGS = (*HOLDOUT_HARD_NEGATIVE_TAGS, *HOLDOUT_POSITIVE_TAGS)
TAGS = {
    "messy_spaces",
    "messy_thai_digits",
    "messy_typo",
    "messy_mixed_script",
    "hard_negative",
    *FAMILY_TAGS,
    *HOLDOUT_TAGS,
}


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
    domain: str | None = None
    length_bucket: str | None = None
    difficulty: str | None = None
    verified_by: str | None = None
    split: str | None = None
    kind: str | None = None


def length_bucket(text: str) -> str:
    if len(text) < SHORT_BELOW:
        return "short"
    return "medium" if len(text) < LONG_FROM else "long"


def _parse(obj: object, line_no: int) -> Sample:
    def bad(msg: str) -> BenchmarkError:
        return BenchmarkError(f"line {line_no}: {msg}")

    if not isinstance(obj, dict):
        raise bad("not an object")
    keys = set(obj)
    if not REQUIRED <= keys:
        raise bad(f"missing field(s): {sorted(REQUIRED - keys)}")
    holdout = bool(keys & (HOLDOUT_FIELDS | {"kind"}))
    if holdout and not HOLDOUT_FIELDS <= keys:
        raise bad(f"missing holdout field(s): {sorted(HOLDOUT_FIELDS - keys)}")
    allowed = ALLOWED_HOLDOUT if holdout else ALLOWED
    if keys - allowed:
        raise bad(f"extra field(s): {sorted(keys - allowed)}")
    sid, text = obj["id"], obj["text"]
    if not isinstance(sid, str) or not _ID.match(sid):
        raise bad("id must match b-NNNN or h-NNNN")
    max_text = MAX_TEXT_HOLDOUT if holdout else MAX_TEXT
    if not isinstance(text, str) or not text or len(text) > max_text:
        raise bad(f"text must be 1..{max_text} characters")
    if holdout:
        if "kind" in obj and obj["kind"] not in KINDS:
            raise bad("unknown kind")
        if obj["domain"] not in DOMAINS:
            raise bad("unknown domain")
        if obj["difficulty"] not in DIFFICULTIES:
            raise bad("unknown difficulty")
        if obj["length_bucket"] != length_bucket(text):
            raise bad("length_bucket does not match text length")
        if not isinstance(obj["verified_by"], str) or not isinstance(obj["split"], str) or not obj["split"]:
            raise bad("verified_by and split must be strings, split non-empty")
    if obj["lang"] not in LANGS:
        raise bad("lang must be th, en or mixed")
    if not isinstance(obj["source"], str) or not obj["source"]:
        raise bad("source must be a non-empty string")
    if not isinstance(obj["verified"], bool):
        raise bad("verified must be a boolean")
    tags = obj.get("tags", [])
    if not isinstance(tags, list) or any(t not in TAGS for t in tags):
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
    extra = {k: obj[k] for k in HOLDOUT_FIELDS | {"kind"} if k in obj} if holdout else {}
    return Sample(sid, text, obj["lang"], ordered, obj["source"], obj["verified"], list(tags), **extra)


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


class Composition(NamedTuple):
    rows: int
    spans: Counter[str]
    tags: Counter[str]


def composition(samples: list[Sample]) -> Composition:
    return Composition(
        len(samples),
        Counter(lab.type for s in samples for lab in s.labels),
        Counter(t for s in samples for t in s.tags),
    )


def check_floors(samples: list[Sample], expected_rows: int | None = EXPECTED_ROWS) -> list[str]:
    """Return a list of floor violations (empty when the composition is acceptable)."""
    comp = composition(samples)
    problems: list[str] = []
    if expected_rows is not None and comp.rows != expected_rows:
        problems.append(f"rows {comp.rows} != {expected_rows}")
    for t in sorted(_TYPES - OPTIONAL_TYPES):
        if comp.spans[t] < MIN_SPANS_PER_TYPE:
            problems.append(f"{t} spans {comp.spans[t]} < {MIN_SPANS_PER_TYPE}")
    if comp.tags["hard_negative"] < MIN_HARD_NEGATIVES:
        problems.append(f"hard_negative rows {comp.tags['hard_negative']} < {MIN_HARD_NEGATIVES}")
    for fam in FAMILY_TAGS:
        if comp.tags[fam] < MIN_PER_FAMILY:
            problems.append(f"{fam} rows {comp.tags[fam]} < {MIN_PER_FAMILY}")
    for tag in sorted(t for t in TAGS if t.startswith("messy_")):
        if comp.tags[tag] < MIN_PER_MESSY_TAG:
            problems.append(f"{tag} rows {comp.tags[tag]} < {MIN_PER_MESSY_TAG}")
    return problems


HOLDOUT_TARGETS = {"positive": 450, "multi": 150, "hard_negative": 300, "clean": 100}
HOLDOUT_TOLERANCE = 0.05


def holdout_kind(sample: Sample) -> str:
    if sample.kind is not None:
        return sample.kind
    if "hard_negative" in sample.tags:
        return "hard_negative"
    if not sample.labels:
        return "clean"
    if "multi_entity" in sample.tags or "long_context" in sample.tags:
        return "multi"
    return "positive"


def check_holdout_floors(samples: list[Sample]) -> list[str]:
    """Return holdout composition problems: each kind within the tolerance of its target."""
    counts = Counter(holdout_kind(s) for s in samples)
    problems: list[str] = []
    for kind, target in HOLDOUT_TARGETS.items():
        low, high = round(target * (1 - HOLDOUT_TOLERANCE)), round(target * (1 + HOLDOUT_TOLERANCE))
        if not low <= counts[kind] <= high:
            problems.append(f"{kind} rows {counts[kind]} outside {low}..{high}")
    total_target = sum(HOLDOUT_TARGETS.values())
    low, high = round(total_target * (1 - HOLDOUT_TOLERANCE)), round(total_target * (1 + HOLDOUT_TOLERANCE))
    if not low <= len(samples) <= high:
        problems.append(f"rows {len(samples)} outside {low}..{high}")
    for domain in sorted(DOMAINS):
        if not any(s.domain == domain for s in samples):
            problems.append(f"no rows for domain {domain}")
    return problems
