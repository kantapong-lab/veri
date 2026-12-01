import importlib.util
import json
from pathlib import Path

import pytest

from veri.eval import benchmark as bm
from veri.eval.metrics import fpr_by_tag, slice_reports
from veri.eval.run import main as eval_main

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("build_holdout", ROOT / "scripts" / "build_holdout.py")
bh = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bh)

ID = "1100100012342"
CARD = "4111111111111111"


def raw(**kw):
    row = {"kind": "single", "domain": "line_cs", "difficulty": "clean", "tags": [],
           "text_marked": f"เลขบัตร [[THAI_ID|{ID}]] ครับ"}
    row.update(kw)
    return row


def test_strip_markup_offsets():
    text, labels = bh.strip_markup("a [[EMAIL|x@example.com]] b [[PHONE|0812345678]]")
    assert text == "a x@example.com b 0812345678"
    assert [(lab["type"], text[lab["start"] : lab["end"]]) for lab in labels] == [
        ("EMAIL", "x@example.com"), ("PHONE", "0812345678")]


@pytest.mark.parametrize(
    "marked",
    ["stray [[ here", "stray ]] here", "[[NOPE|x]]", "[[EMAIL|]]", "[[EMAIL|a [[PHONE|1]] ]]"],
)
def test_strip_markup_rejects(marked):
    with pytest.raises(bh.RowError):
        bh.strip_markup(marked)


def test_convert_row_fields():
    row = bh.convert_row(raw())
    assert row["text"] == f"เลขบัตร {ID} ครับ"
    assert row["labels"] == [{"type": "THAI_ID", "start": 8, "end": 21}]
    assert row["length_bucket"] == "short" and row["lang"] == "th"
    assert (row["source"], row["verified"], row["verified_by"], row["split"]) == ("llm_blind", False, "", "holdout_v1")


def test_length_buckets():
    assert bh.length_bucket("a" * 299) == "short"
    assert bh.length_bucket("a" * 300) == "medium"
    assert bh.length_bucket("a" * 1499) == "medium"
    assert bh.length_bucket("a" * 1500) == "long"


@pytest.mark.parametrize(
    "row",
    [
        raw(text_marked="id [[THAI_ID|1100100012343]]"),
        raw(text_marked="card [[CREDIT_CARD|4111111111111112]]", kind="single"),
        raw(kind="hard_negative", text_marked="x [[EMAIL|a@example.com]]"),
        raw(kind="clean", text_marked="x [[EMAIL|a@example.com]]"),
        raw(text_marked="no markup at all"),
        raw(domain="nope"),
        raw(difficulty="hard"),
        raw(tags=["unknown_tag"]),
        raw(text_marked=""),
    ],
)
def test_convert_row_rejects(row):
    with pytest.raises(bh.RowError):
        bh.convert_row(row)


def test_checksum_helpers_accept_thai_digits():
    assert bh.thai_id_ok("๑-๑๐๐๑-๐๐๐๑๒-๓๔-๒")
    assert not bh.thai_id_ok("1100100012343")
    assert bh.luhn_ok("4111 1111 1111 1111") and not bh.luhn_ok("4111 1111 1111 1112")


def test_negative_kinds_get_tags():
    hn = bh.convert_row(raw(kind="hard_negative", text_marked="order 1234567890123", tags=["order_id"]))
    clean = bh.convert_row(raw(kind="clean", text_marked="hello there"))
    assert hn["tags"] == ["order_id", "hard_negative"] and hn["labels"] == []
    assert clean["tags"] == ["none"]


def write_dir(tmp_path, rows, name="a.jsonl"):
    d = tmp_path / "in"
    d.mkdir(exist_ok=True)
    (d / name).write_text("\n".join(r if isinstance(r, str) else json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return d


def test_dedupe_and_reject_report(tmp_path, capsys):
    rows = [
        raw(text_marked="please call [[PHONE|0812345678]] tomorrow morning about the invoice and the delivery schedule for next week thanks"),
        raw(text_marked="please call [[PHONE|0898765432]] tomorrow morning about the invoice and the delivery schedule for next week thanks"),
        raw(text_marked="completely different mail [[EMAIL|a@example.com]]"),
        "not json",
        raw(text_marked="stray [[ x"),
    ]
    out = tmp_path / "out.jsonl"
    code = bh.main([str(write_dir(tmp_path, rows)), str(out)])
    captured = capsys.readouterr()
    assert code == 0
    assert len(out.read_text(encoding="utf-8").splitlines()) == 2
    assert "near-duplicate" in captured.err and "bad JSON" in captured.err and "stray" in captured.err
    assert "per domain" in captured.out and "per type" in captured.out and "per kind" in captured.out


def test_output_is_deterministic_loadable_and_ids_sequential(tmp_path):
    rows = [raw(text_marked=f"row {i} mail [[EMAIL|u{i}x{i * 7}@example.com]] note {'z' * i}") for i in range(12)]
    d = write_dir(tmp_path, rows)
    a, b = tmp_path / "a.jsonl", tmp_path / "b.jsonl"
    bh.main([str(d), str(a)])
    bh.main([str(d), str(b)])
    assert a.read_bytes() == b.read_bytes()
    samples = bm.load(a)
    assert [s.id for s in samples] == [f"h-{n:04d}" for n in range(1, 13)]
    assert all(s.split == "holdout_v1" and s.domain == "line_cs" for s in samples)


def test_missing_input_dir_and_empty(tmp_path):
    assert bh.main([str(tmp_path / "nope"), str(tmp_path / "o.jsonl")]) == 1
    assert bh.main([str(write_dir(tmp_path, ["bad"])), str(tmp_path / "o.jsonl")]) == 1


def test_converter_does_not_import_detectors():
    source = (ROOT / "scripts" / "build_holdout.py").read_text(encoding="utf-8")
    assert "import veri" not in source and "from veri" not in source


def test_vocabulary_matches_the_loader():
    assert bh.TAGS == bm.TAGS - set(bm.FAMILY_TAGS)
    assert bh.DOMAINS == bm.DOMAINS and bh.DIFFICULTIES == bm.DIFFICULTIES
    assert (bh.SHORT_BELOW, bh.LONG_FROM) == (bm.SHORT_BELOW, bm.LONG_FROM)


def holdout_row(n, text, labels, tags, domain="line_cs", bucket=None):
    return {"id": f"h-{n:04d}", "text": text, "lang": "en", "labels": labels, "source": "llm_blind",
            "verified": False, "tags": tags, "domain": domain,
            "length_bucket": bucket or bm.length_bucket(text), "difficulty": "clean",
            "verified_by": "", "split": "holdout_v1"}


def write_rows(tmp_path, rows):
    p = tmp_path / "h.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return p


def test_loader_accepts_extended_schema_and_rejects_partial(tmp_path):
    good = holdout_row(1, "mail a@example.com", [{"type": "EMAIL", "start": 5, "end": 18}], ["glued"])
    (s,) = bm.load(write_rows(tmp_path, [good]))
    assert s.domain == "line_cs" and s.length_bucket == "short" and s.tags == ["glued"]
    partial = dict(good)
    del partial["split"]
    for bad in (partial, {**good, "domain": "nope"}, {**good, "length_bucket": "long"}, {**good, "difficulty": "x"}):
        with pytest.raises(bm.BenchmarkError):
            bm.load(write_rows(tmp_path, [bad]))


def sample_set(tmp_path):
    rows = [
        holdout_row(1, "mail a@example.com", [{"type": "EMAIL", "start": 5, "end": 18}], [], "line_cs"),
        holdout_row(2, "mail b@example.com " + "x" * 400, [{"type": "EMAIL", "start": 5, "end": 18}], [], "hr_email"),
        holdout_row(3, "ref 1234567890123 shipped", [], ["hard_negative", "barcode13"], "line_cs"),
        holdout_row(4, "hello", [], ["none"], "hr_email"),
    ]
    return bm.load(write_rows(tmp_path, rows))


def test_slice_reports_and_fpr_by_tag(tmp_path):
    samples = sample_set(tmp_path)
    by_domain = slice_reports(samples, "domain")
    assert set(by_domain) == {"hr_email", "line_cs"}
    assert by_domain["line_cs"].per_type[2].tp == 1
    assert set(slice_reports(samples, "length_bucket")) == {"short", "medium"}
    assert fpr_by_tag(samples) == {"barcode13": (0, 1)}


def test_eval_prints_slices_and_holdout_status(tmp_path, capsys):
    p = write_rows(
        tmp_path,
        [holdout_row(1, "mail a@example.com", [{"type": "EMAIL", "start": 5, "end": 18}], [], "line_cs")],
    )
    eval_main(["--dataset", str(p)])
    out = capsys.readouterr().out
    assert "by domain" in out and "by length_bucket" in out and "holdout composition:" in out


def test_holdout_floors(tmp_path):
    samples = sample_set(tmp_path)
    problems = bm.check_holdout_floors(samples)
    assert any("positive" in p for p in problems) and any("rows 4" in p for p in problems)
    assert bm.holdout_kind(samples[2]) == "hard_negative" and bm.holdout_kind(samples[3]) == "clean"


def test_regression_file_has_no_holdout_fields_and_default_dataset():
    from veri.eval.run import DEFAULT_DATASET

    assert DEFAULT_DATASET == "data/regression_unit.jsonl"
    assert (ROOT / "data" / "regression_unit.jsonl").exists()
    assert not (ROOT / "data" / "benchmark.jsonl").exists()


def test_converter_writes_kind_and_loader_counts_it(tmp_path):
    rows = [
        raw(kind="single", text_marked="one mail [[EMAIL|a@example.com]]"),
        raw(kind="multi", tags=["multi_entity"], text_marked="two [[EMAIL|b@example.com]] and [[PHONE|0812345678]] now"),
        raw(kind="positive", tags=["long_context"], text_marked="long one [[EMAIL|c@example.com]] with other words entirely"),
        raw(kind="hard_negative", tags=["order_id"], text_marked="order 1234567890123 shipped yesterday afternoon"),
        raw(kind="clean", text_marked="just some friendly plain words here"),
    ]
    out = tmp_path / "o.jsonl"
    assert bh.main([str(write_dir(tmp_path, rows)), str(out)]) == 0
    samples = bm.load(out)
    assert sorted(bm.holdout_kind(s) for s in samples) == ["clean", "hard_negative", "multi", "positive", "positive"]
    assert {s.kind for s in samples} == {"positive", "multi", "hard_negative", "clean"}


def test_loader_kind_field(tmp_path):
    good = holdout_row(1, "mail a@example.com", [{"type": "EMAIL", "start": 5, "end": 18}], [])
    (s,) = bm.load(write_rows(tmp_path, [{**good, "kind": "positive"}]))
    assert s.kind == "positive" and bm.holdout_kind(s) == "positive"
    with pytest.raises(bm.BenchmarkError):
        bm.load(write_rows(tmp_path, [{**good, "kind": "single"}]))
    with pytest.raises(bm.BenchmarkError):
        bm.load(write_rows(tmp_path, [{"id": "b-0001", "text": "x", "lang": "en", "labels": [], "source": "s",
                                       "verified": False, "kind": "clean"}]))


def test_kind_field_beats_tag_derivation(tmp_path):
    row = {**holdout_row(1, "mail a@example.com", [{"type": "EMAIL", "start": 5, "end": 18}], ["multi_entity"]),
           "kind": "positive"}
    (s,) = bm.load(write_rows(tmp_path, [row]))
    assert bm.holdout_kind(s) == "positive"
