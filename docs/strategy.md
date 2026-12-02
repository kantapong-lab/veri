# VERI strategy

Goal: a Thai-PDPA-aware guardrail API that detects and masks or blocks personal data and secrets in LLM prompts, CPU-only and fast enough to sit inline.

Success metric (Phase 1, on the human-reviewed benchmark): F1 >= 92% on regex-covered types, false positives < 3% on hard negatives, p95 < 25 ms per request, working Docker in < 15 min.
