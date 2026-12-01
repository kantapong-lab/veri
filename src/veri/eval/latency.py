"""veri-latency: p95 latency of POST /v1/guard/input for ~2,000 character prompts.

Default drives the ASGI app in-process; --url hits a live server (stdlib only).
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import urllib.request

FILLER_TH = "ข้อความทดสอบสำหรับการตรวจจับข้อมูลส่วนบุคคลในคำสั่งผู้ใช้ "
FILLER_EN = "Please summarise the quarterly report and draft a short reply to the customer. "
FAKE_ID = "1-0010-00012-34-2"  # synthetic, valid checksum
FAKE_PARTS = [
    f"เลขบัตรประชาชน {FAKE_ID}",
    "โทร 081-234-5678",
    "email: somchai@example.com",
    "บัญชี 123-4-56789-0",
    "no pii here",
]


def make_payloads(size: int = 2000) -> list[str]:
    out = []
    for i in range(len(FAKE_PARTS)):
        parts = FAKE_PARTS[i:] + FAKE_PARTS[:i]
        text = ""
        k = 0
        while len(text) < size:
            text += (FILLER_TH if k % 2 == 0 else FILLER_EN)
            if k % 5 == 4:
                text += parts[(k // 5) % len(parts)] + " "
            k += 1
        out.append(text[:size])
    return out


def percentile(values: list[float], pct: float) -> float:
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round(pct / 100 * len(ordered) + 0.5)) - 1))
    return ordered[idx]


def _run_inprocess(payloads: list[str], runs: int) -> list[float]:
    import time

    from fastapi.testclient import TestClient

    from veri.api.app import create_app
    from veri.api.config import Config

    with tempfile.TemporaryDirectory() as tmp:
        app = create_app(Config(audit_log_path=f"{tmp}/audit.jsonl"))
        with TestClient(app) as client:
            for i in range(20):  # warm up
                client.post("/v1/guard/input", json={"text": payloads[i % len(payloads)]})
            times = []
            for i in range(runs):
                body = {"text": payloads[i % len(payloads)], "profile": "strict_pdpa"}
                t0 = time.perf_counter()
                r = client.post("/v1/guard/input", json=body)
                times.append((time.perf_counter() - t0) * 1000)
                if r.status_code != 200:
                    raise RuntimeError(f"unexpected status {r.status_code}")
            return times


def _run_url(url: str, payloads: list[str], runs: int) -> list[float]:
    import time

    target = url.rstrip("/") + "/v1/guard/input"

    def call(text: str) -> None:
        data = json.dumps({"text": text, "profile": "strict_pdpa"}).encode()
        req = urllib.request.Request(
            target, data=data, headers={"Content-Type": "application/json"}, method="POST"
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            resp.read()
            if resp.status != 200:
                raise RuntimeError(f"unexpected status {resp.status}")

    for i in range(20):
        call(payloads[i % len(payloads)])
    times = []
    for i in range(runs):
        t0 = time.perf_counter()
        call(payloads[i % len(payloads)])
        times.append((time.perf_counter() - t0) * 1000)
    return times


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="veri-latency")
    ap.add_argument("--url", default=None)
    ap.add_argument("--runs", type=int, default=300)
    ap.add_argument("--max-p95-ms", type=float, default=25.0)
    args = ap.parse_args(argv)

    payloads = make_payloads()
    try:
        times = (
            _run_url(args.url, payloads, args.runs)
            if args.url
            else _run_inprocess(payloads, args.runs)
        )
    except Exception as exc:  # noqa: BLE001 - report any transport failure
        print(f"latency run failed: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    p50, p95, worst = percentile(times, 50), percentile(times, 95), max(times)
    mode = args.url or "in-process"
    print(f"latency ({mode}, {len(times)} runs, ~2000 chars): p50 {p50:.2f} ms, p95 {p95:.2f} ms, max {worst:.2f} ms")
    if p95 >= args.max_p95_ms:
        print(f"FAIL: p95 {p95:.2f} ms >= {args.max_p95_ms} ms")
        return 1
    print(f"PASS: p95 < {args.max_p95_ms} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
