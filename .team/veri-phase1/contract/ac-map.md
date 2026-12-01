# AC id to contract and logic

Paths are under `src/veri/` unless noted. Part files: [detectors](detectors.md), [schemas](schemas.md), [guard-input](endpoints/guard-input.md), [healthz](endpoints/healthz.md), [stack](stack.md).

| AC | Home in the contract | Logic or file |
|---|---|---|
| AC-1 | `docs/taxonomy.md`, columns id, severity, PDPA relevance, example, validator, `monitor` action, `strict_pdpa` action; values from [detectors](detectors.md) and ADR 0001 | BE writes the doc (owner BE) |
| AC-2 | [schemas](schemas.md) benchmark line and floors | `scripts/build_benchmark.py` writes `data/benchmark.jsonl`; `eval/benchmark.py` validates; test loads all 500 lines |
| AC-3 | [schemas](schemas.md) `tags`, composition floors, no-real-PII rules | counted by `eval/benchmark.py` against the floors |
| AC-4 | [detectors](detectors.md) `THAI_ID` row, normalization | `detectors/thai_id.py`, `normalize.py` |
| AC-5 | [detectors](detectors.md) `PHONE` row, digit boundary rule | `detectors/phone.py` |
| AC-6 | [detectors](detectors.md) `EMAIL` row | `detectors/email.py` |
| AC-7 | [detectors](detectors.md) `CREDIT_CARD` row | `detectors/credit_card.py` |
| AC-8 | [detectors](detectors.md) `BANK_ACCOUNT` row (keyword window) | `detectors/bank_account.py` |
| AC-9 | [detectors](detectors.md) `SECRET` row | `detectors/secrets.py` |
| AC-10 | [detectors](detectors.md) ReDoS rule | `tests/detectors/` adversarial inputs, each under 100 ms |
| AC-11 | [guard-input](endpoints/guard-input.md) response | `api/routes.py`, `api/schemas.py`, `guard/service.py` |
| AC-12 | [guard-input](endpoints/guard-input.md) profile tables, placeholders, restore rule | `guard/profiles.py`, `guard/masking.py` |
| AC-13 | [guard-input](endpoints/guard-input.md) monitor row, per-detection `action` | `guard/service.py` |
| AC-14 | [guard-input](endpoints/guard-input.md) `ALLOW` row | `guard/service.py` |
| AC-15 | [guard-input](endpoints/guard-input.md) errors table (422, 413) | `api/app.py` handlers and size middleware, `api/routes.py` text limit |
| AC-16 | [healthz](endpoints/healthz.md) | `api/routes.py` |
| AC-17 | [schemas](schemas.md) audit line, Privacy Mode | `api/audit.py`; test greps the log for the input text and every matched value |
| AC-18 | [schemas](schemas.md) eval report, exit codes | `eval/run.py`, `eval/metrics.py` (`veri-eval`) |
| AC-19 | [schemas](schemas.md) hard-negative FPR | `eval/metrics.py` |
| AC-20 | [stack](stack.md) `veri-latency` | `eval/latency.py`; devops runs `veri-latency --url` against the container |
| AC-21 | [stack](stack.md) commands and config; [ownership](ownership.md) devops rows | `Dockerfile`, `docker/**` (devops): CPU only, non-root, versions pinned by `uv.lock`, `HEALTHCHECK` on `/healthz` |
| AC-22 | [stack](stack.md) `veri-verify` | `eval/verify.py` runs pytest, `veri-eval`, `veri-latency` and reports each |

Security items: no auth or rate limit (ADR 0002 risk); raw text never logged (AC-17); 422 handler drops `input`; size limits (AC-15); ReDoS (AC-10).
