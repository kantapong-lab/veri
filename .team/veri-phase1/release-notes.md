# Release notes: VERI Phase 1 (veri-phase1)

Branch `feature/veri-phase1`. Backend only (no UI). Never deployed by the agent; the user deploys.

## Status (read first)

- **Phase 1 acceptance passed** at frozen detector commit `ce08970b0d28c0aedfaf27113f1c5d8c9dfec7b8`.
- **Blind holdout_v4 (AC-18 and AC-19): PASS.** All 1,002 rows were user-verified. Per-type F1: THAI_ID 0.988, PHONE 0.988, EMAIL 1.000, CREDIT_CARD 0.971, BANK_ACCOUNT 0.980, SECRET 0.936. Hard-negative false-positive rate was 2.0% (6/300). See the [v4 score report](../holdout-v4/score.txt).
- **Fresh CPU Docker run (AC-21): PASS, 20.233 seconds of the 15-minute limit.** On 2026-12-07, the user-confirmed fresh `dcss-server-2` VM ran Linux x86_64 with Docker 29.10.1. From the start of `docker build --pull --no-cache`, the image built in 18.691 s and startup plus the first successful localhost `POST /v1/guard/input` took 1.542 s. The API returned `MASK` and `contact [EMAIL_1]`. The container configured user `veri`, a `/healthz` healthcheck, and no GPU device requests. The SSH shell processed a trailing carriage return after printing the verified result and returned 127 after the measurement.
- **Docker latency (AC-20): PASS** in the earlier user-run smoke test. Across 300 prompts of about 2,000 chars, p95 was 20.79 ms against the 25 ms limit. The user also verified health, non-root UID 10001, and privacy-safe audit output.
- **One-command verification (AC-22): PASS.** The manual `veri-verify` run for the frozen detector passed 679 tests. The earlier automated test gate was skipped, as recorded in `qa-report.md`.
- Historical holdout_v2 results remain recorded in `holdout-v2-eval.txt` and `decisions.md`.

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

Not all of these were put to the user; the accepted ones are recorded in `decisions.md`. Full list: `.team/veri-phase1/contract/limitations.md` (historical). Main items:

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
