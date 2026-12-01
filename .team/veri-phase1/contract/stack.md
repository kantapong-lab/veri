# Stack and layout

Platform: web (backend HTTP API only; no UI). Runtime: Python 3.11, CPU only. No `deploy.md` exists, so the runtime match is N/A; the `Dockerfile` uses `python:3.11-slim` (not pinned by digest).

Stack is user-decided (decisions.md 2): Python 3.11, FastAPI, uvicorn, uv, pytest. `pyproject.toml` sets `requires-python = ">=3.11"`, pins `fastapi==0.165.0` and `uvicorn==0.55.0`, dev group `pytest>=8.3`, `httpx>=0.28`; `uv.lock` fixes the rest. Build backend hatchling. Pydantic v2 models only. No linter is added without a decision. BE and QA follow `docs/stacks/fastapi.md`; whole-suite command `uv run pytest`.

## Options considered (hard-to-reverse parts)
| Choice | Options | Picked and why |
|---|---|---|
| Detection engine | A) stdlib `re` plus Python validators; B) the third-party `regex` package; C) Presidio custom recognizers | A. No native dependency, small image, fast. Lookarounds on digit classes replace `\b`, which is unreliable beside Thai script. B is swappable if a boundary case ever needs it. C rejected: Thai support is custom anyway and it adds weight |
| Module split | A) one package; B) `veri.detectors` (pure), `veri.guard` (policy and masking, pure), `veri.api` (HTTP) | B, per decisions.md 2. Detectors and guard import nothing from `veri.api`, so a NER layer can implement the same `Detector` interface without touching HTTP |
| Audit sink | A) append-only JSONL file; B) stdout only; C) database | A, path from env. Matches the user's "JSON-lines audit log"; no datastore to migrate |
| Build vs buy | Detection, masking, audit, eval | build all. Reuse: FastAPI/Pydantic validation. No third-party service, no account, no cost |

## Modules (each under about 300 lines; `eval/benchmark.py` is close to it)
- `src/veri/detectors/`: `types.py`, `normalize.py`, `thai_id.py`, `phone.py`, `email.py`, `credit_card.py`, `bank_account.py`, `bank_cues.py` (context words), `secrets.py`, `public_key.py`, `registry.py`. Details: [detectors](detectors.md)
- `src/veri/guard/`: `profiles.py` (type to action tables), `masking.py`, `service.py` (`guard(text, profile) -> GuardResult`, no HTTP)
- `src/veri/api/`: `app.py` (factory, error handlers, request-id and body-size middleware, docs and OpenAPI routes disabled), `routes.py`, `schemas.py`, `config.py`, `audit.py`
- `src/veri/eval/`: `benchmark.py` (load and validate), `metrics.py`, `run.py` (`veri-eval`), `latency.py` (`veri-latency`), `verify.py` (`veri-verify`)
- `scripts/build_benchmark.py`: seeded generator for `data/regression_unit.jsonl`; `scripts/build_holdout.py`: holdout markup converter
- `tests/`: `detectors/`, `guard/`, `api/`, `eval/`, `docs/`, `scripts/`

## Commands (console scripts in `pyproject.toml`)
- `uv run veri-verify`: the ONE command (AC-22). Runs pytest, `veri-eval` on the regression set, `veri-latency` in-process, then `veri-eval` on `data/holdout_v1.jsonl` as information. Exit 0 only if the first three pass and the holdout run does not exit 2 (invalid file); holdout scores never fail it
- `uv run veri-eval`: flags and exit codes in [schemas](schemas.md)
- `uv run veri-latency [--url URL] [--runs 300] [--max-p95-ms 25]`: about 2,000-character prompts under `strict_pdpa`, 20 warm-up calls. In-process uses FastAPI `TestClient`; `--url` hits a live server with the standard library. Exit `0` pass, `1` p95 at or above the limit, `2` run failed
- Serve: `uv run uvicorn veri.api.app:app --host 0.0.0.0 --port 8000`; tests call `create_app()` with their own config. Install: `uv sync --frozen`

## Config (environment variables, read once at startup in `config.py`)
| Name | Default | Meaning |
|---|---|---|
| `VERI_MAX_TEXT_CHARS` | `10000` | longer `text` gets 413 |
| `VERI_MAX_BODY_BYTES` | `262144` | larger declared body gets 413 before parsing |
| `VERI_AUDIT_LOG_PATH` | `audit/audit.jsonl` | JSONL file, parent dir created if missing; the image sets `/data/audit.jsonl` |
| `VERI_PRIVACY_MODE` | `true` | `0`, `false`, `no`, `off` or empty turn it off, which adds offsets to the audit line; raw text is never logged |

## Container
Single stage: uv 0.13.7, `uv sync --frozen --no-dev`, non-root uid 10001, volume `/data`, port 8000, `HEALTHCHECK` on `/healthz` with the standard library. It holds no tests, dev group or data. The container latency number comes from `veri-latency --url` run outside it. Never built yet.

No authentication, no rate limit in Phase 1 (never deployed). A gateway must provide both before any deployment (ADR 0002).
