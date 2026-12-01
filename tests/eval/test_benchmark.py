"""AC-2, AC-3: benchmark file, loader and composition floors."""
import json
import re
from pathlib import Path

import pytest

from veri.detectors.normalize import normalize
from veri.eval.benchmark import BenchmarkError, check_floors, composition, load

DATA = Path(__file__).resolve().parents[2] / "data" / "benchmark.jsonl"


@pytest.fixture(scope="module")
def samples():
    return load(DATA)


def test_ac2_500_valid_lines_unverified_offsets_match(samples):
    raw_lines = DATA.read_text(encoding="utf-8").split("\n")
    assert raw_lines[-1] == "" and len(raw_lines) - 1 == 500
    assert len(samples) == 500
    assert len({s.id for s in samples}) == 500
    for line in raw_lines[:-1]:
        obj = json.loads(line)
        assert {"id", "text", "lang", "labels", "source", "verified"} <= set(obj)
        assert obj["verified"] is False
        assert obj["source"] == "synthetic-llm-draft"
    for s in samples:
        for lab in s.labels:
            assert 0 <= lab.start < lab.end <= len(s.text)
            assert s.text[lab.start : lab.end].strip() == s.text[lab.start : lab.end]


def test_ac3_composition_floors(samples):
    assert check_floors(samples) == []


def test_ac3_messy_and_hard_negatives_present(samples):
    tags = composition(samples)["tags"]
    for t in ("messy_spaces", "messy_thai_digits", "messy_typo", "messy_mixed_script", "hard_negative"):
        assert tags[t] >= 20
    assert tags["hard_negative"] >= 100
    for s in samples:
        if "hard_negative" in s.tags:
            assert s.labels == []


def test_ac3_no_real_pii_markers(samples):
    for s in samples:
        for lab in s.labels:
            value = s.text[lab.start : lab.end]
            if lab.type == "EMAIL":
                assert re.search(r"@([a-z]+\.)*(example\.(com|org|test)|example\.test)$", value) or value.endswith(
                    (".example.com", ".example.org", ".example.test")
                ), value
            if lab.type == "THAI_ID":
                digits = re.sub(r"\D", "", normalize(value))
                assert digits[1:3] == "00"
            if lab.type == "CREDIT_CARD":
                digits = re.sub(r"\D", "", normalize(value))
                assert digits.startswith(("411111", "4000", "555555", "520000", "601111", "378282", "371449"))


def test_generator_is_deterministic(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "build_benchmark", Path(__file__).resolve().parents[2] / "scripts" / "build_benchmark.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    a, b = mod.build(), mod.build()
    assert a == b and len(a) == 500


# ---- loader rejections
def write(tmp_path, *rows):
    p = tmp_path / "b.jsonl"
    p.write_text("\n".join(r if isinstance(r, str) else json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return p


def good(**kw):
    row = {"id": "b-0001", "text": "hello a@example.com", "lang": "en",
           "labels": [{"type": "EMAIL", "start": 6, "end": 19}], "source": "x", "verified": False}
    row.update(kw)
    return row


@pytest.mark.parametrize(
    "row",
    [
        "not json",
        good(extra=1),
        good(labels=[{"type": "NOPE", "start": 0, "end": 1}]),
        good(labels=[{"type": "EMAIL", "start": 6, "end": 99}]),
        good(labels=[{"type": "EMAIL", "start": 5, "end": 5}]),
        good(labels=[{"type": "EMAIL", "start": 0, "end": 5}, {"type": "PHONE", "start": 3, "end": 8}]),
        good(tags=["unknown_tag"]),
        good(tags=["hard_negative"]),
        good(id="x1"),
        good(lang="fr"),
        good(verified="no"),
        good(text=""),
        good(text="a" * 2001, labels=[]),
    ],
)
def test_loader_rejects(tmp_path, row):
    with pytest.raises(BenchmarkError):
        load(write(tmp_path, row))


def test_loader_rejects_missing_field_duplicate_and_missing_file(tmp_path):
    row = good()
    del row["source"]
    with pytest.raises(BenchmarkError):
        load(write(tmp_path, row))
    with pytest.raises(BenchmarkError):
        load(write(tmp_path, good(), good()))
    with pytest.raises(BenchmarkError):
        load(tmp_path / "missing.jsonl")


def test_loader_accepts_good_row(tmp_path):
    (s,) = load(write(tmp_path, good(tags=["messy_typo"])))
    assert s.tags == ["messy_typo"] and s.labels[0].type == "EMAIL"
