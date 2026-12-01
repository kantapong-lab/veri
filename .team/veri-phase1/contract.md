# Contract: veri-phase1

Backend-only Python service: Thai PII and secret regex guardrail (Layer 1), taxonomy, datasets, one-command verify. No UI, no FE. Governing inputs: ac.md, decisions.md, ADR 0001 (product), ADR 0002 (technical). Aligned with `be/veri-phase1` at 31bf0ab (r4).

## Stack
Platform: web (HTTP API only). Runtime: Python 3.11, CPU only. FastAPI, uvicorn, uv, pytest; stdlib `re` for detection; no database, no third-party service (build everything). Modules, commands, config, container: [stack]

## Detector interface and rules
Six types (`THAI_ID`, `PHONE`, `EMAIL`, `CREDIT_CARD`, `BANK_ACCOUNT`, `SECRET`), Thai-digit normalization, per-type rules and exclusions, public key rule, one overlap rule (union per cluster, V-9): [detectors]

## Endpoints
- `POST /v1/guard/input`: request `{text, profile?}`, response `{request_id, action, latency_ms, detections[{type,confidence,span,action}], sanitized_text, mask_map}`, errors 422 and 413: [guard-input]
- `GET /healthz`: 200 `{"status":"ok"}`, 503 if the audit log is unwritable: [healthz]

## Schemas and migrations
No migrations. Datasets (`data/regression_unit.jsonl`, `data/holdout_v1.jsonl` DEV), holdout fields, audit line, eval exit codes, DoD claim on a blind holdout_v2: [schemas]

## Known limitations and accepted risks
User-accepted risks, approved skips, further residual behaviour, unproven ACs: [limitations]

## File ownership
BE: `src/**`, `tests/**`, `scripts/**`, `data/**`, two docs, `pyproject.toml`, `uv.lock`, README. Devops: Docker and git config files. No FE: [ownership]

## AC id to endpoint or logic
AC-1 to AC-22, each mapped to a contract part and the module that implements it: [ac-map]

## Diagrams
none needed (single process, no datastore beyond an append-only log, no third party; the module layout is in [stack]).

## Decisions
User decisions: `decisions.md`. ADR 0002 (stack and detector architecture): `docs/adr/0002-phase1-stack-and-detector-architecture.md`. Stack note: `docs/stacks/fastapi.md`.

[stack]: contract/stack.md
[detectors]: contract/detectors.md
[guard-input]: contract/endpoints/guard-input.md
[healthz]: contract/endpoints/healthz.md
[schemas]: contract/schemas.md
[limitations]: contract/limitations.md
[ownership]: contract/ownership.md
[ac-map]: contract/ac-map.md
