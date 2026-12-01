# Release notes: VERI Phase 1 (veri-phase1)

Branch `feature/veri-phase1`. Backend only (no UI). Never deployed by the agent; the user deploys.

## Status (read first)

- **Phase 1 Definition of Done: NOT MET.** The user accepted the holdout_v2 result as the Phase 1 result and recorded it as DoD NOT MET (decisions.md, 2026-12-01).
  - `BANK_ACCOUNT` F1 **0.912** < 0.92 required (recall 0.847; 27 of 177 missed).
  - Hard-negative false-positive rate **0.033** (10/300 rows) >= 0.03 allowed.
  - The other five types passed: THAI_ID F1 0.988, PHONE 0.950, EMAIL 1.000, CREDIT_CARD 0.947, SECRET 0.944. (`MICRO` line in the eval: F1 0.958, reported but not a DoD gate.)
  - Source: `holdout-v2-eval.txt`, command `uv run veri-eval --dataset data/holdout_v2.jsonl --min-f1 0.92 --max-fpr 0.03 --require-verified`, exit code 1, verified 1002/1002.
- **A fix informed by this result needs a new blind, user-verified `holdout_v3`** before any DoD claim. Once a fix is informed by it, holdout_v2 counts as a dev set. Outside the skipped gate, `uv run veri-verify` was run by hand on the feature branch with the final detector code (670 passed, PASS); it does not include holdout_v2.
- **Docker (user run, pasted in chat, not run by the agent):** image `veri:phase1` ran; `GET /healthz` ok; `POST /v1/guard/input` with an email returned `MASK` and `contact [EMAIL_1]`; `veri-latency --url`, 300 runs of about 2,000 chars: p50 4.88 ms, **p95 20.79 ms** (< 25 PASS), max 28.63 ms; container user `uid=10001(veri)` (non-root); audit lines carry no raw text, matched value or mask_map, `privacy_mode` true.
- **Not verified:** the AC-21 item "CPU-only Docker image gives a working `/v1/guard/input` in < 15 min on a fresh machine". The user did not report build time. Treat as open.
- **Test gate: SKIPPED, not passed.** `qa-report.md` records "test gate skipped: no `test_command` in .team/config.json, so no test was run." The only pytest result cited here is the manual `veri-verify` run above.

## Changes

- **Threat taxonomy** (`docs/taxonomy.md`): six types `THAI_ID`, `PHONE`, `EMAIL`, `CREDIT_CARD`, `BANK_ACCOUNT`, `SECRET`, each with severity, PDPA relevance, validator and per-profile action.
- **Benchmark tooling**: `data/regression_unit.jsonl` (CI regression set, not quality evidence) and holdout files with `domain`, `length_bucket`, `difficulty`, `verified_by`, `split`, optional `kind`/`tags`. Annotation rules in `docs/annotation-guideline.md`.
- **Regex detectors** (`veri.detectors`, separate from the API layer):
  - `THAI_ID`: 13 digits with mod-11 checksum; Thai digits; 1-4-5-2-1 grouping, or a one-line chain of other groupings that is exactly 13 digits, does not start with 0, and passes the checksum.
  - `PHONE`: Thai mobile and landline, including `+66`/`66` forms.
  - `EMAIL`; `CREDIT_CARD` (Luhn, 13-19 digits, a 13-digit number that passes the ID checksum is never a card).
  - `BANK_ACCOUNT`: only with an account cue nearby (60 characters before, 40 after).
  - `SECRET`: AWS, OpenAI, Stripe, GitHub keys, private key blocks, connection strings.
  - Overlapping matches are reported and masked as one union span, typed by the highest-priority type.
- **API** `POST /v1/guard/input`: request `{text, profile?}`, `profile` defaults to `strict_pdpa` (fail closed). Response `{request_id, action, latency_ms, detections[{type,confidence,span,action}], sanitized_text, mask_map}`. Actions `ALLOW`, `LOG_ONLY`, `MASK`, `BLOCK`.
  - `strict_pdpa`: `THAI_ID`, `PHONE`, `EMAIL`, `BANK_ACCOUNT` = MASK; `CREDIT_CARD`, `SECRET` = BLOCK.
  - `monitor`: every detection LOG_ONLY, text unchanged, top-level `action` reports what `strict_pdpa` would return.
  - Placeholders such as `[THAI_ID_1]` with reversible `mask_map`.
- **Health** `GET /healthz`: 200 `{"status":"ok"}`; 503 `{"status":"unavailable"}` if the audit directory is not writable.
- **Audit log**: JSON lines, one per 200 response, Privacy Mode on by default (no raw text, matched values or mask_map). Audit write failure does not fail the request.
- **Eval and verify commands**: `veri-eval` (exit 1 on threshold fail, 2 invalid, 3 with `--require-verified` on unverified rows), `veri-latency`, `veri-verify` (one command: pytest, benchmark on regression set, latency check).
- **Docker**: `Dockerfile` on `python:3.11-slim`, CPU only, runs as uid 10001 `veri`, `/data` volume, `HEALTHCHECK` on `/healthz`, uvicorn on port 8000.

## Breaking changes

None. First release of the service; no prior API.

## Migrations

None. No database and no migration files in the diff.

## Rollback

- No data migration to reverse.
- Roll back by redeploying the previous image or stopping the `veri:phase1` container. Nothing else changes outside the container.
- Keep the audit log under `/data` (`audit.jsonl`): it is append-only and holds no raw text.

## Deploy hand-off

- **Branch and commit:** `feature/veri-phase1`. Use the head of the branch after closing; deploy the commit the user approves.
- **Migrations to run:** none.
- **New env vars / config** (defaults from `src/veri/api/config.py` and `Dockerfile`):
  - `VERI_MAX_TEXT_CHARS` = 10000 (text over this gives 413 `payload_too_large`)
  - `VERI_MAX_BODY_BYTES` = 262144 (declared `Content-Length` over this gives 413)
  - `VERI_AUDIT_LOG_PATH` = `/data/audit.jsonl` in the image (code default `audit/audit.jsonl`)
  - `VERI_PRIVACY_MODE` = `true` (keep on)
- **Order:**
  1. Build the image from the committed `Dockerfile` (CPU only; record build time to close the < 15 min item).
  2. Mount a volume at `/data` and make it writable for uid 10001.
  3. Run the container on port 8000 behind a gateway. No auth or rate limit in Phase 1 (see Known limitations).
  4. Confirm health: the container healthcheck and `GET /healthz`.
- **Check after:**
  - `GET /healthz` returns 200 `{"status":"ok"}`.
  - `POST /v1/guard/input` with an email returns `MASK`; with a card number returns `BLOCK`.
  - `/data/audit.jsonl` lines contain no raw text or matched values.
  - Latency p95 under 25 ms on your hardware (`veri-latency --url`).
- **Do not deploy to production on the basis of these notes.** The DoD is not met (see Status). The user decides.

## Known limitations

Not all of these were put to the user; the accepted ones are recorded in `decisions.md`. Full list: `.team/veri-phase1/contract/limitations.md` (stale on holdout_v2 and Docker). Main items:

- No authentication and no rate limit; a gateway is required before any deployment (ADR 0002).
- Bank context is wide and counts misspelled keywords (possible false positives). `โอน 1234-567-890` is not detected.
- Emails in SCP or URL userinfo forms are not detected, including `a@example.com:pa/ss`.
- Connection strings with password `password`, `passwd`, `changeme`, `example` or `dummy` are treated as placeholders.
- A Luhn-valid number not starting with 0 (about 1 in 10 barcodes or timestamps) can be `CREDIT_CARD` (over-block).
- A `0X` phone followed by more digit groups can be `CREDIT_CARD` from a later group; `strict_pdpa` blocks (over-block, no leak).
- A phone extension stays unmasked. Only `EMAIL` is suppressed beside public keys, so some real public keys are masked.
- `python:3.11-slim` is not pinned by digest.
- `veri-verify` note: DoD is claimable only from `veri-eval --require-verified` exit 0.

## Not done in Phase 1

Named-entity recognition (names, addresses, plates, organisations), passport, PromptPay, JWT and generic Bearer heuristics, UI, deploy, GPU, benchmark growth to 1,000-2,000 rows, training data.
