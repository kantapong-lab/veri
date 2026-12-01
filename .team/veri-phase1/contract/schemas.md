# Schemas

No database and no migrations. Three file or wire formats follow. HTTP request and response schemas are on the endpoint page: [guard-input](endpoints/guard-input.md).

## Benchmark line (`data/benchmark.jsonl`, UTF-8, one JSON object per line, `\n` separated)
```json
{"id":"b-0001","text":"...","lang":"th","labels":[{"type":"THAI_ID","start":10,"end":27}],"source":"synthetic-llm-draft","verified":false,"tags":["messy_spaces"]}
```
| Field | Type | Rule |
|---|---|---|
| `id` | string | unique, `b-` + 4 digits |
| `text` | string | non-empty, at most 2,000 characters |
| `lang` | string | `th`, `en` or `mixed` |
| `labels` | array | objects `{type,start,end}`; `type` is a `DetectionType`; offsets are code points, end exclusive; `text[start:end]` is the value; labels do not overlap; `[]` for a negative |
| `source` | string | `synthetic-llm-draft` for generated rows; a reviewer may change it to `reviewed` |
| `verified` | boolean | `false` on every generated row; only the user flips it after review |
| `tags` | array of string, optional | closed vocabulary below. ADDITIVE to the user's schema (D-8, user-confirmed): needed so AC-3 and the false-positive rate are countable |

`tags` vocabulary: `messy_spaces`, `messy_thai_digits`, `messy_typo`, `messy_mixed_script`, `hard_negative`. Rule: a `hard_negative` row has `labels == []`.

Composition floors (the generator and `veri.eval.benchmark` check them; AC-2, AC-3):
- exactly 500 rows; at least 30 labelled spans per `DetectionType`
- at least 100 `hard_negative` rows, at least 10 for each lookalike family: 13-digit non-ID (bad checksum), failing-Luhn 13-19 digits, 10-12 digits with no keyword, `@` without a valid address, phone-like digits inside a longer number, near-miss key prefixes
- at least 20 rows for each `messy_*` tag
- Labels state what Layer 1 is EXPECTED to find under the AC. Obfuscation that is out of scope (zero-width, homoglyphs) is not a positive label
- No real PII: IDs use province digits `00` (no real province) with a valid checksum; cards use public test numbers or test-BIN ranges; emails use `example.com`, `example.org` or `.test`; keys are random fakes; phone numbers avoid copied real data. Reviewer confirms during review

The loader rejects (exit 2 in `veri-eval`): bad JSON, a missing or extra field other than `tags`, an unknown type or tag, offsets out of range, a label whose slice is empty, duplicate ids.

## Audit log line (`VERI_AUDIT_LOG_PATH`, JSON lines, appended once per answered `POST /v1/guard/input`)
```json
{"ts":"2026-12-01T10:00:00.123Z","request_id":"3f2a...","profile":"strict_pdpa","action":"MASK","types":["EMAIL","THAI_ID"],"counts":{"EMAIL":1,"THAI_ID":1},"text_len":120,"latency_ms":1.42,"privacy_mode":true}
```
- Never present: `text`, `sanitized_text`, `mask_map`, any matched value or a hash of one
- `types` sorted unique; `counts` per type; `ts` UTC ISO-8601 with `Z`
- `VERI_PRIVACY_MODE=false` adds `"spans":[{"type":"EMAIL","start":4,"end":20}]` only
- Only 200 responses are audited; 413 and 422 rejections are not (open question O-1 in the ADR)
- Each write opens the file in append mode, writes one line and closes it (no handle held across requests, per `docs/stacks/fastapi.md`); a `threading.Lock` keeps lines whole
- A write failure is printed to stderr and the request still answers (fail open for availability; D-9)

## Eval report (stdout of `veri-eval`)
Per-type table `type | TP | FP | FN | precision | recall | F1` for all six types (every Phase 1 type is regex-covered); a micro row; `hard-negative FPR = hard_negative rows with at least one detection / hard_negative rows`; `verified: n/N`.
- A TP is an exact match of type, start and end. Per-type F1 below `--min-f1` (default 0.92) fails; FPR at or above `--max-fpr` (default 0.03) fails
- A type with zero labels in the benchmark fails (cannot be measured)
- Exit codes: `0` pass; `1` threshold failed; `2` benchmark invalid or unreadable; `3` `--require-verified` set and some row has `verified=false`
- Unverified rows are scored like any other and the report ends with `DoD-eligible: no (n unverified)`. The DoD is claimable only on a run with `--require-verified` that exits 0 (ADR 0001)
