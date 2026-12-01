"""Convert blind-generator markup files into data/holdout_v1.jsonl.

Input rows: {kind, domain, difficulty, tags, text_marked} with spans written
inline as [[TYPE|value]]. This script never imports or calls a detector; the
THAI_ID and CREDIT_CARD checks below are standalone label sanity checks.

Usage: uv run python scripts/build_holdout.py <in_dir> <out.jsonl>
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from pathlib import Path

SEED = 20261202
SOURCE = "llm_blind"
SPLIT = "holdout_v1"
TYPES = {"THAI_ID", "PHONE", "EMAIL", "CREDIT_CARD", "BANK_ACCOUNT", "SECRET"}
DOMAINS = {"finance_chat", "line_cs", "hr_email", "dev_support", "rag_contract", "medical_legal"}
DIFFICULTIES = {"clean", "messy_real"}
NEGATIVE_KINDS = {"hard_negative", "clean"}
KINDS = {"positive", "multi", "hard_negative", "clean"}
KIND_ALIASES = {
    "single": "positive", "pattern": "positive", "pattern_positive": "positive",
    "multi_long": "multi", "long": "multi", "multi_entity": "multi",
}
HARD_NEGATIVE_TAGS = {
    "tracking_number", "order_id", "barcode13", "invalid_id_checksum_context", "invalid_luhn_16",
    "price_or_date", "version_or_time", "placeholder_secret", "public_key", "url_no_password",
    "git_ssh_url", "handle_not_email", "product_code_plate_like",
}
POSITIVE_TAGS = {
    "messy_spaces", "thai_digits", "glued", "typo_keyword", "bank_short_name", "multi_entity",
    "long_context", "mixed_script", "none",
}
BASE_TAGS = {"messy_spaces", "messy_thai_digits", "messy_typo", "messy_mixed_script", "hard_negative"}
TAGS = BASE_TAGS | HARD_NEGATIVE_TAGS | POSITIVE_TAGS
SHORT_BELOW = 300
LONG_FROM = 1500
JACCARD_LIMIT = 0.85
THAI_DIGITS = str.maketrans("๐๑๒๓๔๕๖๗๘๙", "0123456789")
MARKUP = re.compile(r"\[\[([A-Z_]+)\|(.*?)\]\]", re.S)


class RowError(ValueError):
    pass


def length_bucket(text: str) -> str:
    if len(text) < SHORT_BELOW:
        return "short"
    return "medium" if len(text) < LONG_FROM else "long"


def thai_id_ok(value: str) -> bool:
    digits = re.sub(r"\D", "", value.translate(THAI_DIGITS))
    if len(digits) != 13:
        return False
    total = sum(int(digits[i]) * (13 - i) for i in range(12))
    return (11 - total % 11) % 10 == int(digits[12])


def luhn_ok(value: str) -> bool:
    digits = re.sub(r"\D", "", value.translate(THAI_DIGITS))
    if not 13 <= len(digits) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = int(ch)
        if i % 2 == 1:
            d = d * 2 - 9 if d * 2 > 9 else d * 2
        total += d
    return total % 10 == 0


def strip_markup(marked: str) -> tuple[str, list[dict]]:
    pieces: list[str] = []
    labels: list[dict] = []
    length = 0
    cursor = 0
    for m in MARKUP.finditer(marked):
        plain = marked[cursor : m.start()]
        if "[[" in plain or "]]" in plain:
            raise RowError("stray [[ or ]] outside a span")
        typ, value = m.group(1), m.group(2)
        if typ not in TYPES:
            raise RowError(f"unknown type {typ}")
        if not value or "[[" in value or "]]" in value:
            raise RowError("empty span or nested markup")
        pieces.append(plain)
        length += len(plain)
        labels.append({"type": typ, "start": length, "end": length + len(value), "value": value})
        pieces.append(value)
        length += len(value)
        cursor = m.end()
    tail = marked[cursor:]
    if "[[" in tail or "]]" in tail:
        raise RowError("stray [[ or ]] outside a span")
    pieces.append(tail)
    return "".join(pieces), labels


def guess_lang(text: str) -> str:
    thai = sum(1 for c in text if "฀" <= c <= "๿" and not c.isdigit())
    latin = sum(1 for c in text if c.isascii() and c.isalpha())
    total = thai + latin
    if total == 0 or thai / total > 0.9:
        return "th"
    return "en" if thai / total < 0.1 else "mixed"


def convert_row(raw: object) -> dict:
    if not isinstance(raw, dict):
        raise RowError("not an object")
    kind, domain, difficulty = raw.get("kind"), raw.get("domain"), raw.get("difficulty")
    tags, marked = raw.get("tags", []), raw.get("text_marked")
    if not isinstance(kind, str) or not kind:
        raise RowError("kind missing")
    if domain not in DOMAINS:
        raise RowError("unknown domain")
    if difficulty not in DIFFICULTIES:
        raise RowError("unknown difficulty")
    if not isinstance(tags, list) or any(t not in TAGS for t in tags):
        raise RowError("unknown tag")
    if not isinstance(marked, str) or not marked.strip():
        raise RowError("text_marked missing")
    text, spans = strip_markup(marked)
    for sp in spans:
        if text[sp["start"] : sp["end"]] != sp["value"]:
            raise RowError("span offsets do not match the value")
        if sp["type"] == "THAI_ID" and not thai_id_ok(sp["value"]):
            raise RowError("THAI_ID label fails the national ID checksum")
        if sp["type"] == "CREDIT_CARD" and not luhn_ok(sp["value"]):
            raise RowError("CREDIT_CARD label fails Luhn")
    if kind in NEGATIVE_KINDS and spans:
        raise RowError(f"{kind} row must have no markup")
    if kind not in NEGATIVE_KINDS and not spans:
        raise RowError("positive row has no markup")
    tag_set = list(dict.fromkeys(tags))
    kind = KIND_ALIASES.get(kind, kind)
    if kind not in KINDS:
        kind = "multi" if {"multi_entity", "long_context"} & set(tag_set) else "positive"
    if kind == "hard_negative" and "hard_negative" not in tag_set:
        tag_set.append("hard_negative")
    if kind == "clean" and "none" not in tag_set:
        tag_set.append("none")
    labels = [{"type": sp["type"], "start": sp["start"], "end": sp["end"]} for sp in spans]
    return {
        "text": text,
        "lang": guess_lang(text),
        "labels": labels,
        "source": SOURCE,
        "verified": False,
        "tags": tag_set,
        "domain": domain,
        "length_bucket": length_bucket(text),
        "difficulty": difficulty,
        "verified_by": "",
        "split": SPLIT,
        "kind": kind,
    }


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    return len(a & b) / len(a | b)


def convert_dir(in_dir: Path) -> tuple[list[dict], list[str]]:
    rows: list[dict] = []
    rejects: list[str] = []
    token_sets: list[set[str]] = []
    for path in sorted(in_dir.glob("*.jsonl")):
        for n, line in enumerate(path.read_text(encoding="utf-8").split("\n"), start=1):
            if not line.strip():
                continue
            where = f"{path.name}:{n}"
            try:
                row = convert_row(json.loads(line))
            except json.JSONDecodeError:
                rejects.append(f"{where}: bad JSON")
                continue
            except RowError as exc:
                rejects.append(f"{where}: {exc}")
                continue
            tokens = set(row["text"].split())
            dup = next((i for i, t in enumerate(token_sets) if jaccard(tokens, t) > JACCARD_LIMIT), None)
            if dup is not None:
                rejects.append(f"{where}: near-duplicate of an earlier row (Jaccard > {JACCARD_LIMIT})")
                continue
            token_sets.append(tokens)
            rows.append(row)
    return rows, rejects


def finalize(rows: list[dict], seed: int = SEED) -> list[dict]:
    rows = list(rows)
    random.Random(seed).shuffle(rows)
    out = []
    for n, row in enumerate(rows, start=1):
        out.append({"id": f"h-{n:04d}", **row})
    return out


def summary(rows: list[dict]) -> str:
    kinds = Counter(r["kind"] for r in rows)
    domains = Counter(r["domain"] for r in rows)
    types = Counter(lab["type"] for r in rows for lab in r["labels"])
    lines = [f"rows: {len(rows)}"]
    for title, counter in (("kind", kinds), ("domain", domains), ("type", types)):
        lines.append(f"per {title}: " + ", ".join(f"{k}={counter[k]}" for k in sorted(counter)))
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("in_dir")
    ap.add_argument("out")
    args = ap.parse_args(argv)
    in_dir = Path(args.in_dir)
    if not in_dir.is_dir():
        print(f"not a directory: {in_dir}", file=sys.stderr)
        return 1
    rows, rejects = convert_dir(in_dir)
    if rejects:
        print(f"rejected {len(rejects)} row(s):", file=sys.stderr)
        for r in rejects:
            print("  " + r, file=sys.stderr)
    if not rows:
        print("no usable rows", file=sys.stderr)
        return 1
    print(summary(rows))
    out_rows = finalize(rows)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        for r in out_rows:
            f.write(json.dumps(r, ensure_ascii=False, separators=(",", ":")) + "\n")
    print(f"wrote {len(out_rows)} rows to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
