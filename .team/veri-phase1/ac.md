# Acceptance criteria: veri-phase1

## Stories
- US-1 As a maintainer, I want a threat taxonomy so detector scope and actions are documented.
- US-2 As a maintainer, I want a labelled benchmark so detection quality is measurable.
- US-3 As a developer, I want regex detectors so PII and secrets in prompts are found.
- US-4 As an app developer, I want POST /v1/guard/input so I can screen prompts with a profile.
- US-5 As a compliance owner, I want privacy-safe audit logs.
- US-6 As an operator, I want one Docker image and one command to verify everything.

## AC (Given/When/Then; one line each)
- AC-1 Given docs/taxonomy.md, when read, then each type lists id, severity, PDPA relevance, example, validator and per-profile action. [AC-1] P0
- AC-2 Given data/benchmark.jsonl, when loaded, then it has 500 lines, each valid {id,text,lang,labels[{type,start,end}],source,verified}, verified=false initially, and offsets match text. [AC-2] P0
- AC-3 Given the benchmark, when counted, then it includes messy forms (spaces, Thai digits, typos, mixed Thai-English) and hard negatives (e.g. 13-digit non-IDs, failing-Luhn numbers, bank-like digits without keyword), and no real PII. [AC-3] P0
- AC-4 Given a 13-digit string with valid mod-11 checksum, in Arabic or Thai digits, with spaces or dashes, when scanned, then THAI_ID is detected with exact span; invalid-checksum is not. [AC-4] P0
- AC-5 Given Thai mobile (0[689]x, +66, 66, separators) and landline (02, 0[3-7]x) numbers, when scanned, then PHONE is detected; digits embedded in longer numbers are not. [AC-5] P0
- AC-6 Given valid emails, when scanned, then EMAIL is detected; plain text with @ but no valid address is not. [AC-6] P0
- AC-7 Given 13-19 digit card numbers with separators, when scanned, then CREDIT_CARD is detected only if Luhn passes. [AC-7] P0
- AC-8 Given a bank account number, when a context keyword (e.g. บัญชี, account, acct, ธนาคาร) is nearby, then BANK_ACCOUNT is detected; without keyword it is not. [AC-8] P0
- AC-9 Given AWS, OpenAI, Stripe, GitHub keys, private key blocks and connection strings, when scanned, then SECRET is detected. [AC-9] P0
- AC-10 Given adversarial inputs (long digit runs, repeated separators, 2,000+ chars), when scanned, then each detector finishes in < 100 ms (no catastrophic backtracking). [AC-10] P0
- AC-11 Given valid POST /v1/guard/input {text, profile}, when called, then 200 with {request_id, action, latency_ms, detections[{type,confidence,span}], sanitized_text, mask_map}. [AC-11] P0
- AC-12 Given profile strict_pdpa, when text has ID, phone, email or bank account, then action=MASK and placeholders like [THAI_ID_1] replace spans, and mask_map restores the original; card or secret gives BLOCK. [AC-12] P0
- AC-13 Given profile monitor, when PII is present, then sanitized_text equals input, all detections are LOG_ONLY, and action equals what strict_pdpa would return. [AC-13] P0
- AC-14 Given no detections, when called, then action=ALLOW and sanitized_text equals input. [AC-14] P0
- AC-15 Given a missing text, wrong type or unknown profile, when called, then 422; given text over the size limit, then rejection (413 or 422). [AC-15] P1
- AC-16 Given GET /healthz, when called, then 200. [AC-16] P0
- AC-17 Given Privacy Mode default, when requests are handled, then one JSON line per request is appended (request_id, action, types, counts, latency) with no raw text or matched values. [AC-17] P0
- AC-18 Given the reviewed benchmark, when the eval script runs, then F1 >= 92% per regex-covered type and prints per-type P/R/F1; below threshold exits non-zero. [AC-18] P0
- AC-19 Given hard negatives, when run, then false-positive rate < 3%. [AC-19] P0
- AC-20 Given prompts up to ~2,000 chars on CPU in Docker, when benchmarked, then p95 < 25 ms. [AC-20] P0
- AC-21 Given a fresh machine, when the Docker image builds and runs, then /v1/guard/input works in < 15 min; image is CPU-only, non-root, pinned deps, with healthcheck. [AC-21] P1
- AC-22 Given the repo, when one command runs, then pytest and the benchmark script both execute and report. [AC-22] P0

## Traceability
| Requirement | AC |
|---|---|
| Taxonomy | AC-1 |
| Benchmark | AC-2, AC-3 |
| Thai national ID: 13 digits, mod-11 checksum (`(11 - sum(d_i*(13-i), i=1..12) mod 11) mod 10 == d13`); accept spaced/dashed `X-XXXX-XXXXX-XX-X` and Thai digits (๐-๙). Checksum cuts false positives. | AC-4 |
| Thai mobile numbers: `0[689]x-xxx-xxxx`, `+66`/`66` forms, separators; landline `02`, `0[3-7]x`. | AC-5 |
| Bank account / PromptPay (phone or ID), credit card (Luhn), passport, email, Thai-script and Arabic digits, zero-width/space obfuscation. | AC-8, AC-7, AC-6, AC-4 (passport, PromptPay, zero-width obfuscation: out of scope per D-2) |
| Secrets: AWS keys (`AKIA…`), GitHub tokens (`ghp_`), JWT, private-key PEM headers, generic API-key assignments, Bearer tokens. | AC-9 (JWT, generic API-key, Bearer: out of scope per D-2; OpenAI/Stripe keys and connection strings added by user) |
| ReDoS safety | AC-10 |
| API `POST /v1/guard/input`: request `{text, profile?}`, response `{action, profile, findings[{category,start,end,severity}], latency_ms}`. Never echo or log raw matched values (return offsets/masked preview only). Size limit on `text`, 422 on bad input, `/healthz`. | AC-11, AC-15, AC-16, AC-17 (the user's response shape governs: request_id, action, latency_ms, detections[{type,confidence,span}], sanitized_text, mask_map) |
| Profiles, masking | AC-12..AC-14 |
| Health, audit, privacy | AC-16, AC-17 |
| DoD metrics, one command | AC-18..AC-22 |
| Docker | AC-21 |

## Out of scope
NER (names, addresses, plates, orgs), passport, PromptPay, JWT/Bearer generic heuristics, UI, deploy, GPU, benchmark growth to 1,000-2,000, training data.
