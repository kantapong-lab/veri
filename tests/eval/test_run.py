"""AC-18, AC-19: eval script, thresholds, exit codes."""
import json
from pathlib import Path

from veri.eval.benchmark import load
from veri.eval.metrics import evaluate
from veri.eval.run import main

DATA = Path(__file__).resolve().parents[2] / "data" / "benchmark.jsonl"
ID = "1100100012342"


def rows_for_all_types(verified=False):
    """Tiny benchmark: a correct positive per type, plus one hard negative."""
    items = [
        ("THAI_ID", f"id {ID}"),
        ("PHONE", "tel 0812345678"),
        ("EMAIL", "mail a@example.com"),
        ("CREDIT_CARD", "card 4111111111111111"),
        ("BANK_ACCOUNT", "บัญชี 1234567890"),
        ("SECRET", "key " + "AKIA" + "ABCDEFGH12345678"),
    ]
    rows = []
    for n, (typ, text) in enumerate(items, start=1):
        value = text.split(" ", 1)[1] if typ != "BANK_ACCOUNT" else "1234567890"
        start = text.index(value)
        rows.append({"id": f"b-{n:04d}", "text": text, "lang": "en",
                     "labels": [{"type": typ, "start": start, "end": start + len(value)}],
                     "source": "t", "verified": verified})
    rows.append({"id": "b-0007", "text": "ref 1234567890123", "lang": "en", "labels": [],
                 "source": "t", "verified": verified, "tags": ["hard_negative"]})
    return rows


def write(tmp_path, rows):
    p = tmp_path / "b.jsonl"
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return str(p)


def test_ac18_prints_per_type_table_and_passes(tmp_path, capsys):
    code = main(["--benchmark", write(tmp_path, rows_for_all_types())])
    out = capsys.readouterr().out
    assert code == 0
    for name in ("THAI_ID", "PHONE", "EMAIL", "CREDIT_CARD", "BANK_ACCOUNT", "SECRET", "MICRO"):
        assert name in out
    assert "precision" in out and "recall" in out and "F1" in out
    assert "DoD-eligible: no (7 unverified)" in out and "verified: 0/7" in out


def test_ac18_below_threshold_exits_1(tmp_path, capsys):
    rows = rows_for_all_types()
    rows[1]["labels"][0]["end"] -= 1  # wrong span: a miss and a false positive
    assert main(["--benchmark", write(tmp_path, rows)]) == 1
    assert "PHONE: F1" in capsys.readouterr().out


def test_ac18_type_without_labels_fails(tmp_path, capsys):
    rows = [r for r in rows_for_all_types() if not r["labels"] or r["labels"][0]["type"] != "SECRET"]
    assert main(["--benchmark", write(tmp_path, rows)]) == 1
    assert "SECRET: no labels" in capsys.readouterr().out


def test_ac18_invalid_benchmark_exits_2(tmp_path):
    p = tmp_path / "bad.jsonl"
    p.write_text("nope\n", encoding="utf-8")
    assert main(["--benchmark", str(p)]) == 2
    assert main(["--benchmark", str(tmp_path / "missing.jsonl")]) == 2


def test_ac18_require_verified(tmp_path, capsys):
    assert main(["--benchmark", write(tmp_path, rows_for_all_types()), "--require-verified"]) == 3
    p = write(tmp_path, rows_for_all_types(verified=True))
    assert main(["--benchmark", p, "--require-verified"]) == 0
    assert "DoD-eligible: yes" in capsys.readouterr().out


def test_ac19_hard_negative_fpr_counts_rows():
    rows = rows_for_all_types()
    rows.append({"id": "b-0008", "text": "ref 1100100012342", "lang": "en", "labels": [],
                 "source": "t", "verified": False, "tags": ["hard_negative"]})
    import tempfile

    with tempfile.TemporaryDirectory() as d:
        report = evaluate(load(write(Path(d), rows)))
    assert report.hard_negative_rows == 2 and report.hard_negative_hits == 1
    assert report.fpr == 0.5


def test_ac19_fpr_over_max_exits_1(tmp_path, capsys):
    rows = rows_for_all_types()
    rows[-1]["text"] = "ref 1100100012342"  # a valid ID labelled as a hard negative
    assert main(["--benchmark", write(tmp_path, rows)]) == 1
    assert "FPR" in capsys.readouterr().out


def test_real_benchmark_scores_pass_unverified(capsys):
    """Scores the generated benchmark. NOT a DoD claim: rows are unverified."""
    assert main(["--benchmark", str(DATA)]) == 0
    assert main(["--benchmark", str(DATA), "--require-verified"]) == 3
    report = evaluate(load(DATA))
    assert report.fpr < 0.03
    assert all(s.f1 >= 0.92 for s in report.per_type)
