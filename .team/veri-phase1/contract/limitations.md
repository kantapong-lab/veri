# Known limitations and accepted risks (Phase 1)

Rules: [detectors](detectors.md). "Leak" means the value passes unmasked and unblocked.

## Accepted by the user (2026-12-01)
| Risk | Effect | Source |
|---|---|---|
| Bank context is wide (60 before, 40 after, across lines) and counts misspelled keywords | possible false positives | D-15..D-30 approval |
| Unusual grouping with only a weak cue, for example `โอน 1234-567-890`, is not detected | leak | same |
| Emails in SCP or URL userinfo forms are not detected, including `a@example.com:pa/ss`, `https://a.test;alice@example.com` and Thai text glued between a URL and an address | leak | same (D-19) |
| A connection string whose whole password is `password`, `passwd`, `changeme`, `example` or `dummy` is treated as a placeholder | leak if real | D-19, B-24 |
| An ID in a grouping other than 1-4-5-2-1 is missed when another number follows it on the same line, joined by spaces, dashes or dots | leak | D-36 |
| A phone extension stays unmasked | partial leak | same (D-20) |
| Only emails are suppressed beside public keys, so some real public keys are masked or blocked | over-mask | V-5 |
| An email placed as the comment of a structurally valid SSH key line passes | leak | V-5 (only `EMAIL` may be suppressed there) |
| A Luhn-valid number not starting with `0` (about 1 in 10 barcodes, millisecond timestamps, `+66` or `66` phones followed by digits) can be `CREDIT_CARD` | over-block | V-3, V-6 |
| A `0X` phone followed by more digit groups can be `CREDIT_CARD` from a later group, for example `081-234-5678 005 007` or `02-123-4567 000009`; `PHONE` is hidden and `strict_pdpa` blocks | over-block, no leak; revisit only if holdout_v2 shows it matters | B-23 |

## Skipped with approval (D-30)
- Placeholder markers `test` and `your` (and the others) can drop a real key
- A phrase such as `account manager` before a phone number reads it as `BANK_ACCOUNT` (masked under the wrong type)
- `veri-eval` prints `DoD-eligible: yes` for any fully verified file, including the regression set
- A chunked body without `Content-Length` is not size-checked by the middleware; the text limit still applies
- `python:3.11-slim` is not pinned by digest

## Further behaviour, not individually put to the user
- A second-pass `THAI_ID` replaces a `PHONE` or `BANK_ACCOUNT` inside its span (D-40). A phone that starts before the span is dropped whole, so that start stays unmasked: the `+` of a `+66` form, or a parenthesised prefix such as `(081)` when the digits after it form the chain. An email whose local part or domain holds such a chain is dropped too, so the rest of the address stays unmasked (rare). Partial leak
- Unrelated numbers forming a 13-digit chain that passes the checksum (about 1 in 10), for example a date followed by a time, are reported as `THAI_ID`. Over-mask
- An ID in a grouping other than 1-4-5-2-1 is also missed when another number precedes it in the same chain, when it starts with `0`, or when it is split by a tab, no-break space, en dash or any other character outside space, `-` and `.` (D-36, D-38). Leak
- A phone written with extra digits as one unseparated run is not `PHONE` (D-32)
- A contiguous 13-digit ID followed by more digit groups can form a longer Luhn-valid `CREDIT_CARD` (block instead of mask)
- Card numbers with a non-final group shorter than 3 digits, or with `.` separators, are not detected
- A connection string whose password has characters outside the listed set (for example `#`, `^`, `(`) is not detected
- A phone-shaped number after only a weak cue (for example `พร้อมเพย์`) is `PHONE`, not `BANK_ACCOUNT`
- Account keywords match as substrings (`accounts`, `account_no`). A `\r\n\r\n` blank line does not cut the bank window
- `veri-verify` passes if the holdout_v1 run crashes with exit 1, and skips it silently if the file is missing

## Scope and operations
- Spans are code points; UTF-16 clients must convert
- No authentication or rate limit; a gateway is required before any deployment (ADR 0002)
- Only 200 responses are audited; an audit write failure does not fail the request
- AC-18 and AC-19 are unproven: no verified rows exist and holdout_v2 is not built. AC-21 and the Docker part of AC-20 are unverified: the image has not been built
- `README.md` is not written yet
