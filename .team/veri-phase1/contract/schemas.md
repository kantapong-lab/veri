# Schemas

No database and no migrations. HTTP request and response schemas are on the endpoint page: [guard-input](endpoints/guard-input.md).

## Datasets (UTF-8, one JSON object per line, `\n` separated, blank lines skipped)
| File | Rows | Ids, `source` | Role |
|---|---|---|---|
| `data/regression_unit.jsonl` | 500 | `b-`, `synthetic-llm-draft` | CI regression set, default of `veri-eval`. Written alongside the detectors, so not quality evidence |
| `data/holdout_v1.jsonl` | 1,002 | `h-`, `llm_blind` | DEV set (D-28): rows may be read and used to tune rules; no DoD claim |
| holdout_v2 (not built) | holdout targets below | `h-` or `b-` plus 4 digits | fresh blind set, the only source of a DoD claim |

All current rows are `verified=false`.

## Row, common fields
```json
{"id":"b-0001","text":"...","lang":"th","labels":[{"type":"THAI_ID","start":10,"end":27}],"source":"synthetic-llm-draft","verified":false,"tags":["messy_spaces"]}
```
| Field | Type | Rule |
|---|---|---|
| `id` | string | unique, `b-` or `h-` plus 4 digits (the prefix is not tied to the row kind) |
| `text` | string | non-empty; at most 2,000 characters, or 10,000 for a holdout row |
| `lang` | string | `th`, `en` or `mixed` |
| `labels` | array | objects with exactly `type`, `start`, `end`; `type` is a `DetectionType`; code points, end exclusive, `0 <= start < end <= len(text)`; no overlaps; `[]` for a negative |
| `source` | string | non-empty |
| `verified` | boolean | `false` on every generated row; only the user flips it after review |
| `tags` | array of string, optional | closed vocabulary below (additive to the user's schema, D-8) |

## Holdout fields
A row with any of these five fields or `kind` is a holdout row and must carry all five.
| Field | Type | Rule |
|---|---|---|
| `domain` | string | `finance_chat`, `line_cs`, `hr_email`, `dev_support`, `rag_contract`, `medical_legal` |
| `length_bucket` | string | must match the text: `short` under 300 characters, `medium` 300-1,499, `long` 1,500 and over |
| `difficulty` | string | `clean` or `messy_real` |
| `verified_by` | string | reviewer name; empty until reviewed |
| `split` | string | non-empty, for example `holdout_v1` |
| `kind` | string, optional | `positive`, `multi`, `hard_negative`, `clean`; if absent it is derived from tags and labels |

Holdout composition (printed by `veri-eval`, never changes the exit code): positive 450, multi 150, hard_negative 300, clean 100, total 1,000, each within 5%; every domain present.

## Tags
- Base: `messy_spaces`, `messy_thai_digits`, `messy_typo`, `messy_mixed_script`, `hard_negative` (a row with it has `labels == []`)
- Regression families (V-2): `hn_id_bad_checksum`, `hn_luhn_fail`, `hn_bank_no_keyword`, `hn_at_no_address`, `hn_phone_embedded`, `hn_key_near_miss`
- Holdout hard negative: `tracking_number`, `order_id`, `barcode13`, `invalid_id_checksum_context`, `invalid_luhn_16`, `price_or_date`, `version_or_time`, `placeholder_secret`, `public_key`, `url_no_password`, `git_ssh_url`, `handle_not_email`, `product_code_plate_like`
- Holdout positive: `messy_spaces`, `thai_digits`, `glued`, `typo_keyword`, `bank_short_name`, `multi_entity`, `long_context`, `mixed_script`, `none`

## Regression floors (checked by `scripts/build_benchmark.py` and `tests/eval/test_benchmark.py`, not by `veri-eval`)
- exactly 500 rows; at least 30 spans per type; at least 100 `hard_negative` rows; at least 10 per `hn_*` family; at least 20 per base `messy_*` tag
- a bad-checksum 13-digit negative must not qualify as a card either (the generator makes it fail Luhn)

## Data rules
- Synthetic only, no real PII; fake keys. Email labels use `example.com`, `example.net`, `example.org`, `.test` or `.example` (D-25)
- Labelling rules: `docs/annotation-guideline.md`
- `scripts/build_holdout.py` converts `[[TYPE|value]]` markup without importing detectors; it checks ID checksum and Luhn on labels and drops near-duplicates (Jaccard over 0.85)
- holdout_v1 edits after generation: `kind` added (D-15); 186 email domains in 120 rows made same-length `.test` (D-24)
- Suspect holdout_v1 labels, left unchanged: h-0134, h-0213, h-0380, h-0606, h-0653, h-0806

The loader rejects (exit 2): unreadable file, bad JSON, missing or extra field, bad id, text length, `lang`, `source`, `verified`, holdout value, unknown type or tag, bad or overlapping labels, labelled `hard_negative`, duplicate id. `veri-eval` also exits 2 on zero rows.

## Audit log line (`VERI_AUDIT_LOG_PATH`, appended once per answered `POST /v1/guard/input`)
```json
{"ts":"2026-12-01T10:00:00.123Z","request_id":"3f2a...","profile":"strict_pdpa","action":"MASK","types":["EMAIL","THAI_ID"],"counts":{"EMAIL":1,"THAI_ID":1},"text_len":120,"latency_ms":1.42,"privacy_mode":true}
```
- Never present: `text`, `sanitized_text`, `mask_map`, any matched value or a hash of one
- `types` sorted unique; `counts` per type; `ts` UTC ISO-8601 with `Z`
- `VERI_PRIVACY_MODE=false` adds `"spans":[{"type":"EMAIL","start":4,"end":20}]` only
- Only 200 responses are audited (ADR 0002, O-1)
- Each write opens, appends one line and closes, under a `threading.Lock`
- A write failure prints to stderr and the request still answers (D-9)

## Eval (`veri-eval [--dataset PATH] [--min-f1 0.92] [--max-fpr 0.03] [--require-verified]`; `--benchmark` is an alias)
- Report: `type | TP | FP | FN | precision | recall | F1` for six types plus a micro row; `hard-negative FPR` = `hard_negative` rows with any detection / those rows; `verified: n/N`; where rows allow, F1 by `domain` and `length_bucket`, FPR per tag, holdout composition
- TP is an exact match of type, start and end. Fails: any type F1 below `--min-f1`, a type with no labels, FPR at or above `--max-fpr`
- Exit codes: `0` pass; `1` threshold failed; `2` dataset invalid, unreadable or empty; `3` `--require-verified` and some row unverified
- A pass with unverified rows ends `DoD-eligible: no (n unverified)`

## Definition-of-done claim (D-28, procedure)
All of: a fresh blind holdout_v2 never used to tune a detector, regex, threshold or keyword; labels verified by the user, every row `verified=true` with `verified_by` filled; `uv run veri-eval --dataset <holdout_v2> --require-verified` exits 0. The tool checks only `verified`; blindness and `verified_by` are checked by people.
