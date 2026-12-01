# Stack and layout

Platform: web (backend HTTP API only; no UI). Runtime: Python 3.11, CPU only. No `deploy.md` exists yet: runtime match is N/A until devops writes it; devops must pin `python:3.11-slim`-class image to the same minor.

Stack is user-decided (decisions.md 2): Python 3.11, FastAPI, uvicorn, uv, pytest. Exact dependency versions come from `uv.lock`, never from this file; FastAPI is 0.x (minor releases may break), so BE pins the exact version (stack note `docs/stacks/fastapi.md` saw 0.165.0, marked verify) and bumps it deliberately. `pyproject.toml` sets `requires-python = ">=3.11"`. Pydantic v2 models only. No linter is added without a decision. BE and QA follow `docs/stacks/fastapi.md`; whole-suite command `uv run pytest`.

## Options considered (hard-to-reverse parts)
| Choice | Options | Picked and why |
|---|---|---|
| Detection engine | A) stdlib `re` plus Python validators; B) the third-party `regex` package; C) Presidio custom recognizers | A. No native dependency, small image, fast. Lookarounds on digit classes replace `\b`, which is unreliable beside Thai script. B only if a Thai-script boundary case fails in tests (swappable: one import). C rejected: Thai support is custom anyway and it adds weight |
| Module split | A) one package; B) `veri.detectors` (pure), `veri.guard` (policy and masking, pure), `veri.api` (HTTP) | B, per decisions.md 2. Detectors and guard import nothing from `veri.api`, so Layer 2 (NER) can be added behind the same `Detector` interface without touching HTTP |
| Audit sink | A) append-only JSONL file; B) stdout only; C) database | A, path from env. Matches the user's "JSON-lines audit log"; no datastore to migrate. B/C add nothing the AC needs |
| Build vs buy | Detection, masking, audit, eval | build all (no provider needed). Reuse: FastAPI/Pydantic validation, `httpx` for the test client and latency script. No third-party service, no account, no cost |

## Modules (BE creates these files up front; each stays under about 300 lines)
- `src/veri/detectors/`: `types.py` (Detection, DetectionType, Detector), `normalize.py`, `thai_id.py`, `phone.py`, `email.py`, `credit_card.py`, `bank_account.py`, `secrets.py`, `registry.py` (run all, resolve overlaps). Details: [detectors](detectors.md)
- `src/veri/guard/`: `profiles.py` (type to action tables), `masking.py`, `service.py` (`guard(text, profile) -> GuardResult`, no HTTP)
- `src/veri/api/`: `app.py` (factory, error handlers, body-size middleware), `routes.py`, `schemas.py` (Pydantic models), `config.py` (env), `audit.py`
- `src/veri/eval/`: `benchmark.py` (load and validate JSONL), `metrics.py`, `run.py` (`veri-eval`), `latency.py` (`veri-latency`), `verify.py` (`veri-verify`)
- `scripts/build_benchmark.py`: seeded generator for `data/benchmark.jsonl`
- `tests/`: `detectors/`, `guard/`, `api/`, `eval/`, one file per concern

## Commands (console scripts in `pyproject.toml`)
- `uv run veri-verify`: the ONE command (AC-22). Runs pytest, then `veri-eval` (default flags, so unverified samples only warn), then `veri-latency`; prints a summary; exit 0 only if all three pass
- `uv run veri-eval [--benchmark PATH] [--min-f1 0.92] [--max-fpr 0.03] [--require-verified]`
- `uv run veri-latency [--url URL] [--runs 300] [--max-p95-ms 25]`: default drives the ASGI app in-process through `httpx`; `--url` hits a live server (devops uses it against the container)
- Serve: `uv run uvicorn veri.api.app:app --host 0.0.0.0 --port 8000` (`app.py` exposes module-level `app = create_app()`; tests call `create_app()` with their own config). Install: `uv sync --frozen`

## Config (environment variables, read once at startup in `config.py`)
| Name | Default | Meaning |
|---|---|---|
| `VERI_MAX_TEXT_CHARS` | `10000` | longer `text` gets 413 |
| `VERI_MAX_BODY_BYTES` | `262144` | larger declared body gets 413 before parsing |
| `VERI_AUDIT_LOG_PATH` | `audit/audit.jsonl` | JSONL file, parent dir created if missing; Docker sets an absolute path on a volume writable by the non-root user |
| `VERI_PRIVACY_MODE` | `true` | `false` adds per-detection offsets to the audit line; raw text is never logged in Phase 1 either way |

No authentication, no rate limit in Phase 1 (internal, never deployed). A gateway must provide both before any deployment; recorded in ADR 0002.
