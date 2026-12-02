# Plan: veri-phase1

## Phase 1: Taxonomy and benchmark (P0)
Goal: define scope and measurement before code. value high / cost low / risk low.
- P0 Taxonomy doc (AC-1)
- P0 500-sample JSONL benchmark with messy forms and hard negatives (AC-2, AC-3)
- P0 Eval script skeleton (P/R/F1, exit code) (AC-18, AC-19)
Exit: benchmark validates; eval runs against a stub. Depends on: none.

## Phase 2: Layer 1 detectors (P0)
Goal: regex detectors in `veri.detectors`. value high / cost med / risk med (Thai digit and boundary handling).
- P0 ID, phone, email, card, bank-with-context, secrets (AC-4..AC-9)
- P0 ReDoS tests (AC-10)
Exit: detector tests pass; eval reports numbers. Depends on: Phase 1.

## Phase 3: API, profiles, audit (P0)
Goal: working guard endpoint. value high / cost med / risk low.
- P0 /v1/guard/input, masking, mask_map, profiles, healthz, audit log (AC-11..AC-14, AC-16, AC-17)
- P1 Validation and size limit (AC-15)
Exit: API tests pass. Depends on: Phase 2.

## Phase 4: Packaging and DoD (P0/P1)
Goal: reproducible proof. value high / cost low / risk med (p95 in Docker).
- P0 One-command pytest + benchmark (AC-22); latency check (AC-20); metrics gates (AC-18, AC-19)
- P1 CPU Docker image, 15-minute fresh-machine check (AC-21)
Exit: all DoD numbers met on the user-reviewed benchmark. Depends on: Phase 3, user review of benchmark.

## Deferred (P2)
Benchmark growth, NER, passport, PromptPay: need heavier dependencies or data; later phases.
