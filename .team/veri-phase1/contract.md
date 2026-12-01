# Contract: veri-phase1

Backend-only Python service: Thai PII and secret regex guardrail (Layer 1), taxonomy, 500-sample benchmark, one-command verify. No UI, no FE. Governing inputs: ac.md, decisions.md, ADR 0001 (product), ADR 0002 (technical).

## Stack
Platform: web (HTTP API only). Runtime: Python 3.11, CPU only. FastAPI, uvicorn, uv, pytest; stdlib `re` for detection; no database, no third-party service (build everything). Options and reasons: [stack]

## Detector interface and rules
Six types (`THAI_ID`, `PHONE`, `EMAIL`, `CREDIT_CARD`, `BANK_ACCOUNT`, `SECRET`), length-preserving Thai-digit normalization, per-type validators, ReDoS rules, one overlap rule: [detectors]

## Endpoints
- `POST /v1/guard/input`: request `{text, profile?}`, response `{request_id, action, latency_ms, detections[{type,confidence,span,action}], sanitized_text, mask_map}`, errors 422 and 413: [guard-input]
- `GET /healthz`: 200 `{"status":"ok"}`, 503 if the audit directory is unwritable: [healthz]

## Schemas and migrations
No migrations. Benchmark JSONL line and composition floors, audit log line, eval report and exit codes: [schemas]

## File ownership
BE: `src/**`, `tests/**`, `scripts/**`, `data/**`, `docs/taxonomy.md`, `pyproject.toml`, `uv.lock`, README. Devops: `Dockerfile`, `.dockerignore`, `docker/**`, `.gitignore`. No FE: [ownership]

## AC id to endpoint or logic
AC-1 to AC-22, each mapped to a contract part and the module that implements it: [ac-map]

## Diagrams
none needed (single process, no datastore beyond an append-only log, no third party; the module layout is in [stack]).

## Decisions
ADR 0002 (stack and detector architecture, risks): `docs/adr/0002-phase1-stack-and-detector-architecture.md`. Stack note: `docs/stacks/fastapi.md` (read; contract aligned in r2).

[stack]: contract/stack.md
[detectors]: contract/detectors.md
[guard-input]: contract/endpoints/guard-input.md
[healthz]: contract/endpoints/healthz.md
[schemas]: contract/schemas.md
[ownership]: contract/ownership.md
[ac-map]: contract/ac-map.md
