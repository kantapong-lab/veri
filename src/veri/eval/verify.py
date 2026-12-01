"""veri-verify: the one command. pytest, then veri-eval, then veri-latency."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HOLDOUT = ROOT / "data" / "holdout_v1.jsonl"
INVALID_DATASET = 2


def _step(name: str, cmd: list[str]) -> int:
    print(f"\n=== {name} ===", flush=True)
    return subprocess.call(cmd, cwd=ROOT)


def main(argv: list[str] | None = None) -> int:
    py = sys.executable
    steps = [
        ("pytest", [py, "-m", "pytest", "-q"]),
        ("veri-eval", [py, "-m", "veri.eval.run"]),
        ("veri-latency", [py, "-m", "veri.eval.latency"]),
    ]
    results = [(name, _step(name, cmd)) for name, cmd in steps]
    holdout_code = None
    if HOLDOUT.exists():
        holdout_code = _step(
            "holdout_v1 (informational)",
            [py, "-m", "veri.eval.run", "--dataset", str(HOLDOUT)],
        )
    print("\n=== summary ===")
    for name, code in results:
        print(f"{name:<14}{'PASS' if code == 0 else f'FAIL (exit {code})'}")
    ok = all(code == 0 for _, code in results) and holdout_code != INVALID_DATASET
    if holdout_code is not None:
        effect = "invalid file, fails the run" if holdout_code == INVALID_DATASET else "does not affect the result"
        print(f"{'holdout_v1':<14}reported (exit {holdout_code}), {effect}")
    print("veri-verify: " + ("PASS" if ok else "FAIL"))
    print("Note: DoD is claimable only from `veri-eval --require-verified` exit 0 (human-reviewed benchmark).")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
