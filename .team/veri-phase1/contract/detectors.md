# Detector interface and rules (package `veri.detectors`)

## Interface
- `DetectionType`: string enum `THAI_ID`, `PHONE`, `EMAIL`, `CREDIT_CARD`, `BANK_ACCOUNT`, `SECRET`
- `Detection`: frozen dataclass `(type, start, end, confidence)`. `start`/`end` are Python `str` indices (Unicode code points) into the ORIGINAL text, end exclusive. No field holds the matched value
- `Detector`: protocol with `type: DetectionType` and `scan(text: str) -> list[Detection]`. Pure, stateless, thread-safe, patterns compiled at import
- `scan(text: str) -> list[Detection]` in `registry.py`: runs every detector, resolves overlaps, returns sorted by `start`

## Normalization (`normalize.py`)
- Thai digits to Arabic by a 1:1 `str.translate` table. The result has the SAME length as the input, so offsets never shift. Detectors match on the normalized copy and report offsets that are valid in the original
- No other rewriting (no stripping of separators, no zero-width removal: obfuscation is out of scope, D-2)
- Digit boundary rule: a digit-based match must not touch another digit (Arabic or Thai) on either side. Use lookarounds on `0-9` and the Thai digit range, never `\b`
- ReDoS rule (AC-10): bounded quantifiers only, no nested quantifiers, no alternation of overlapping branches under `*`/`+`. Every detector is tested on 2,000+ character digit runs, separator runs and near-miss inputs and must finish in under 100 ms

## Per-type rules
| Type | Match | Validator | Confidence |
|---|---|---|---|
| `THAI_ID` | 13 digits, optional single `-` or space between groups 1-4-5-2-1; Arabic or Thai digits | mod-11 checksum on the 13 digits | 0.99 |
| `PHONE` | mobile `0` + `6`,`8` or `9` + 8 digits; landline `02` + 7 digits, or `0` + `3`-`7` + 7 digits (9 digits total); `+66` or `66` replaces the leading `0`; separators space, `-`, `.` | digit-count and prefix only | 0.90 |
| `EMAIL` | `local@domain.tld`: ASCII local part, at least one dot in the domain, TLD of 2 or more letters; bounded lengths | a bare `@`, `@handle` or `a@b` is not an email | 0.95 |
| `CREDIT_CARD` | 13 to 19 digits, optional single space or `-` between groups of 4 (any grouping) | Luhn | 0.97 |
| `BANK_ACCOUNT` | 10 to 12 digits, optional single `-` or space between groups | a context keyword within 40 characters before or 20 after the number on the same line; keywords `บัญชี`, `เลขที่บัญชี`, `ธนาคาร`, `account`, `acct`, `a/c`, case-insensitive; a typo of the keyword is not a keyword | 0.80 |
| `SECRET` | AWS access key id `AKIA`/`ASIA` + 16 uppercase alphanumerics; OpenAI `sk-` and `sk-proj-` keys; Stripe `sk_live_`/`sk_test_`/`rk_live_` keys; GitHub `ghp_`/`gho_`/`ghu_`/`ghs_`/`ghr_`/`github_pat_` tokens; a private key block from `-----BEGIN ... PRIVATE KEY-----` through its `END` line (span covers the whole block; an unterminated block covers to end of text); connection strings `scheme://user:password@host...` for postgres, postgresql, mysql, mongodb, redis, amqp | prefix and length only | 1.0 (known prefix), 0.9 (connection string) |

The BANK_ACCOUNT span is the number only, not the keyword. Exact token lengths for key formats are the BE's to confirm against the stack note and vendor docs; fixtures must be fake keys.

## Overlap resolution (one rule, in `registry.py`)
1. Priority, highest first: `SECRET`, `CREDIT_CARD`, `THAI_ID`, `EMAIL`, `BANK_ACCOUNT`, `PHONE`
2. Walk detections by priority; keep one unless it overlaps (shares any code point with) an already kept one; ties inside a type keep the longer, then the earlier
3. Result sorted by `start`. No two kept detections overlap, so masking never nests

## What is deliberately not detected
Names, addresses, plates, organizations (NER), passport, PromptPay, JWT and Bearer heuristics, generic `api_key=` assignments, zero-width or homoglyph obfuscation.
