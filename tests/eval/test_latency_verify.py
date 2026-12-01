"""AC-20 (in-process latency tool) and AC-22 (one command)."""
from veri.eval import latency, verify


def test_ac20_payloads_are_about_2000_chars_with_pii():
    payloads = latency.make_payloads()
    assert all(len(p) == 2000 for p in payloads)
    from veri.detectors import scan

    assert any(scan(p) for p in payloads)


def test_ac20_latency_p95_under_25ms_in_process(capsys):
    code = latency.main(["--runs", "80", "--max-p95-ms", "25"])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "p95" in out and "PASS" in out


def test_ac20_latency_fails_over_budget(capsys):
    assert latency.main(["--runs", "30", "--max-p95-ms", "0.0001"]) == 1


def test_percentile():
    assert latency.percentile([1, 2, 3, 4, 5, 6, 7, 8, 9, 10], 95) == 10
    assert latency.percentile([5], 95) == 5


def test_ac22_verify_runs_pytest_eval_and_latency(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(verify, "HOLDOUT", tmp_path / "none.jsonl")
    calls = []
    monkeypatch.setattr(verify, "_step", lambda name, cmd: calls.append((name, cmd)) or 0)
    assert verify.main() == 0
    assert [n for n, _ in calls] == ["pytest", "veri-eval", "veri-latency"]
    assert "veri-verify: PASS" in capsys.readouterr().out


def test_verify_reports_holdout_without_failing_on_it(monkeypatch, capsys, tmp_path):
    holdout = tmp_path / "holdout_v1.jsonl"
    holdout.write_text("x", encoding="utf-8")
    monkeypatch.setattr(verify, "HOLDOUT", holdout)
    calls = []
    monkeypatch.setattr(verify, "_step", lambda name, cmd: calls.append(name) or (1 if "holdout" in name else 0))
    assert verify.main() == 0
    assert calls[-1].startswith("holdout_v1") and len(calls) == 4
    assert "holdout_v1" in capsys.readouterr().out


def test_verify_fails_if_the_holdout_file_is_invalid(monkeypatch, capsys, tmp_path):
    holdout = tmp_path / "holdout_v1.jsonl"
    holdout.write_text("x", encoding="utf-8")
    monkeypatch.setattr(verify, "HOLDOUT", holdout)
    monkeypatch.setattr(verify, "_step", lambda name, cmd: 2 if "holdout" in name else 0)
    assert verify.main() == 1
    assert "veri-verify: FAIL" in capsys.readouterr().out


def test_ac22_verify_fails_if_any_step_fails(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(verify, "HOLDOUT", tmp_path / "none.jsonl")
    monkeypatch.setattr(verify, "_step", lambda name, cmd: 1 if name == "veri-eval" else 0)
    assert verify.main() == 1
    out = capsys.readouterr().out
    assert "veri-eval" in out and "FAIL" in out


def test_ac22_console_scripts_declared():
    import tomllib
    from pathlib import Path

    scripts = tomllib.loads((Path(__file__).resolve().parents[2] / "pyproject.toml").read_text("utf-8"))["project"]["scripts"]
    assert set(scripts) == {"veri-verify", "veri-eval", "veri-latency"}
