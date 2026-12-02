# 0001. Phase 1 MVP scope and strict_pdpa actions

Status: Accepted
Kind: product
Date: 2026-12-01

## Context
User decisions fix order (taxonomy + benchmark first, then regex Layer 1), stack, detector types and profiles. The user left BLOCK vs MASK per type under `strict_pdpa` to PM.

## Decision
- Scope: regex detectors only for Thai national ID, Thai phone, email, credit card, bank account (context keyword required), secrets. NER, passport, PromptPay, JWT-only/generic API-key heuristics are out of Phase 1.
- `strict_pdpa`: national ID = MASK, phone = MASK, email = MASK, bank account = MASK; credit card = BLOCK, secrets = BLOCK. Overall action is the most severe across detections (BLOCK > MASK > LOG_ONLY > ALLOW; no detections = ALLOW).
- `monitor`: text unchanged, no masking; `action` reports what `strict_pdpa` would return.
- Privacy Mode on by default: audit log never stores raw text or matched values.
- Benchmark ships 500 LLM-drafted samples, `verified=false` until the user reviews; the definition-of-done numbers count only after review.

## Consequences
- Secrets and cards never reach the LLM; IDs stay usable via reversible placeholders.
- Passport and PromptPay gaps are accepted and documented.
- DoD cannot be formally claimed until human review is done.

## Alternatives considered
- National ID = BLOCK: safer but breaks legitimate flows; masking is reversible, so rejected.
- Card = MASK: cards are rarely needed by an LLM; BLOCK chosen.
- Include NER now: heavy deps, breaks CPU/15-minute goal.
