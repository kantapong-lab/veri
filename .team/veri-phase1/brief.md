# Brief: veri-phase1

## Context
Greenfield: worktree holds only `.gitignore` and `.team/`. No code, docs, baseline or brain. Request says "see decisions in session" but no decisions reached the repo (`requirements.md` absent, checkpoint "Decisions in force: none"). All choices below are `[assumed]` until the PM or user confirms.

## From the second brain
No existing knowledge (`.team/brain` absent).

## Options
Detection engine:
- A. Pure regex + checksum validators, YAML pattern registry. Fast, deterministic, CPU-only, auditable. Misses free-text names/addresses. **Recommended** (matches "Layer 1 regex guardrail").
- B. Regex + Thai NER (PyThaiNLP/WangchanBERTa). Better recall on names, but heavy deps, slower, breaks "CPU Docker, small" goal. Defer to a later layer.
- C. Presidio custom recognizers. Mature framework, but Thai support is custom anyway and adds weight.

Stack `[assumed]`: Python 3.11+, FastAPI + Pydantic v2, uvicorn, pytest, `python:3.11-slim` image, no GPU. Regex via stdlib `re` (consider `regex` only if Thai-script boundaries need it; `\b` is unreliable in Thai since there are no spaces).

Profiles `[assumed]`: `monitor` = detect and log, always allow (action `allow`, findings returned). `strict_pdpa` = block (or mask) on any PII category; secrets blocked in both.

Benchmark: 500 labelled samples, JSONL, ~even split positive/negative-lookalike, synthetic (no real PII). Report per-category precision/recall/F1 plus p50/p95 latency. One command (`make eval` or `python -m veri.eval`) prints a table and exits non-zero below threshold.

## Must-not-miss requirements
- Thai national ID: 13 digits, mod-11 checksum (`(11 - sum(d_i*(13-i), i=1..12) mod 11) mod 10 == d13`); accept spaced/dashed `X-XXXX-XXXXX-XX-X` and Thai digits (๐-๙). Checksum cuts false positives.
- Thai mobile numbers: `0[689]x-xxx-xxxx`, `+66`/`66` forms, separators; landline `02`, `0[3-7]x`.
- Bank account / PromptPay (phone or ID), credit card (Luhn), passport, email, Thai-script and Arabic digits, zero-width/space obfuscation.
- Secrets: AWS keys (`AKIA…`), GitHub tokens (`ghp_`), JWT, private-key PEM headers, generic API-key assignments, Bearer tokens.
- Taxonomy doc: category id, severity, PDPA relevance (PDPA B.E. 2562 s.26 sensitive data), example, validator, profile action.
- API `POST /v1/guard/input`: request `{text, profile?}`, response `{action, profile, findings[{category,start,end,severity}], latency_ms}`. Never echo or log raw matched values (return offsets/masked preview only). Size limit on `text`, 422 on bad input, `/healthz`.
- ReDoS safety: no nested quantifiers; test worst-case inputs; length cap.
- Benchmark data must be synthetic; ID samples generated with valid checksum, plus invalid-checksum negatives.
- Docker: non-root, CPU only, pinned deps, healthcheck.

## References
- PDPA B.E. 2562 (Thailand), s.26 sensitive categories (not fetched, `[assumed]` from knowledge)
- FastAPI docs https://fastapi.tiangolo.com ; Presidio https://microsoft.github.io/presidio/ (not fetched)

## Level reached
L0/L1-lite. Stopped: greenfield, regex path has no hard-to-reverse choice. No external fetch done; all facts above are `[assumed]` from knowledge and need a spike. Open questions for PM: (1) block vs mask under `strict_pdpa`; (2) exact category list and thresholds (e.g. recall >= 0.95); (3) is Thai name/address in scope for Layer 1; (4) response on `monitor` includes findings? Spike for devops: build the slim image, confirm size and cold start.
