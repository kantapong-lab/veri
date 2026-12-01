# Detector interface and rules (package `veri.detectors`)

Matches `be/veri-phase1` at 31bf0ab. Residual risks: [limitations](limitations.md).

## Interface
- `DetectionType`: string enum `THAI_ID`, `PHONE`, `EMAIL`, `CREDIT_CARD`, `BANK_ACCOUNT`, `SECRET`
- `Detection`: frozen dataclass `(type, start, end, confidence)`. `start`/`end` are Python `str` indices (Unicode code points) into the ORIGINAL text, end exclusive. No field holds the matched value
- `Detector`: protocol with `type: DetectionType` and `scan(text: str) -> list[Detection]`. Pure, stateless, thread-safe, patterns compiled at import
- `scan(text: str) -> list[Detection]` in `registry.py`: runs every detector, applies the public key rule, unions overlapping detections, returns sorted by `start`

## Normalization and shared rules
- `normalize.py`: Thai digits to Arabic by a 1:1 `str.translate` table, so length and offsets never change. `THAI_ID`, `PHONE`, `CREDIT_CARD` and `BANK_ACCOUNT` match on the normalized copy; `EMAIL` and `SECRET` match the original. No other rewriting
- Digit boundary: a digit-based match never touches another digit (Arabic or Thai) on either side
- ReDoS (AC-10): no ambiguous repetition (quantifiers are bounded, or repeat over disjoint character classes as in the ID chain pattern); each detector finishes in under 100 ms on 2,000+ character adversarial input

## Per-type rules
| Type | Match and validator | Confidence |
|---|---|---|
| `THAI_ID` | see below; 13 digits, mod-11 checksum | 0.99 |
| `PHONE` | see below; prefix and digit count only | 0.90 |
| `EMAIL` | ASCII local part (1-64), dotted domain, alphabetic TLD (2-24); exclusions below | 0.95 |
| `CREDIT_CARD` | see below; Luhn | 0.97 |
| `BANK_ACCOUNT` | see below; account context | 0.80 |
| `SECRET` | see below; known prefix, PEM header or connection string | 1.0 (key, PEM), 0.9 (connection string) |

## THAI_ID
Two passes, both requiring the checksum; their spans are merged without duplicates. The span runs from the first digit to the last.
- First pass: groups 1-4-5-2-1 with an optional single `-` or space at each group boundary
- Second pass (D-36): a whole one-line chain of digit groups joined by any run of ASCII space, `-` or `.`, with exactly 13 digits and not starting with `0` (Arabic or Thai). No part of a longer chain is taken; any other character (newline, tab, no-break space, en dash, comma, `/`) ends the chain (D-38)

## PHONE
Separators are space, `.` or `-`, optional unless marked "required".
- Local mobile: `0[689]x` + 3 + 4 digits; or `0[689]` + 4 + 4 with the first separator required
- Local landline: `02` (also `0 2`, `0-2`, `0.2`) + 3 + 4; `0[3-7]x` + 3 + 3; `0X-XXX-XXXX` with X = 3-7 and both separators required
- The leading prefix group may be in parentheses, for example `(02)`, `(081)`
- International: `+66`, `(+66)` or `66` replaces the leading `0`, optionally followed by `0` or `(0)`. After it: the national forms above without the leading `0` and without parentheses, or a mobile (starts 6, 8, 9; 9 digits) in uneven groups where every group after a separator has at least 3 digits
- An extension (`ต่อ`, `ext`, `#`) is not part of the span

## EMAIL
Not an email:
- git SSH remote: the match is followed by `:` and a path that starts with `~` or `/`, contains `/` after a run of `A-Za-z0-9_.-`, or ends in `.git`
- URL userinfo: in the same whitespace-free token (200 characters back at most) a `://` precedes the match with none of `/ ? # " ' , < > \ |` between them
- any address inside a structurally valid SSH public key line (see below)

## CREDIT_CARD
- 13-19 digits as digit runs joined by exactly one space or `-` (may be mixed); every run except the last has at least 3 digits
- Left to right: from each run, the longest chain that passes Luhn wins; scanning resumes after it
- A candidate whose first digit is `0` (Arabic or Thai) is never a card, at any length (V-6). A later run may still start a candidate (D-31; accepted B-23)
- 13 digits that pass the Thai ID checksum are never a card. 13 digits that fail it follow the same conditions as 14-19 digits; there is no leading-4 rule (V-1, V-3)

## BANK_ACCOUNT
The span is the number only. The detector calls the phone detector internally.
- Common candidates: 10-12 contiguous digits, or groups 3-1-5-1, 3-3-4, 4-4-4, 3-6-1, 4-6, 3-7, 1-4-5-1, 2-4-4 with one separator kind (`-` or space) throughout
- Unusual candidates: 2-4 groups of 3-9 digits, one separator kind, 10-12 digits in total; also a 4-4-4 match inside a longer chain of 4-digit blocks
- Window: 60 characters before and 40 after, across lines, cut at a blank line (`\n\n`)
- Strong cues (case-insensitive): `บัญชี`, `บัญช`, `ธนาคาร`, `บ/ช`, `บช.`, standalone `บช`, `account`, `acount`, `accnt`, `acct`, `acnt`, `a/c`, `bank`. Misspellings count (D-17)
- Weak cues: Thai bank names and short names (`กสิกร`, `ไทยพาณิชย์`, `กรุงเทพ`, `กรุงไทย`, `ทหารไทย`, `ออมสิน`, `กรุงศรี`, `ธกส`/`ธ.ก.ส`), `โอน`, `ชำระ`, `ยอดเข้า`, `พร้อมเพย์`, `krungsri`, `kbank`, `transfer`, `deposit`, upper-case `BAY`, and as words `scb`, `ktb`, `bbl`, `ttb`, `gsb`, `baac`, `uob`, `cimb`, `tisco`, `lh`, `wire`
- Negative cues: parcel, order, ticket, receipt, invoice, tax invoice, barcode, serial, SKU, shipment, carrier, reference or transaction number, case, `PO`, patient or `HN`, and phone words, in Thai and English (exact list: `bank_cues.py`)
- Common candidate that is not phone-shaped: needs a strong or weak cue in the window, and the nearest cue must be no farther than the nearest negative cue. A negative cue AFTER the number is ignored when a strong or weak cue leads into the number (same line, within 30 characters, no digit between)
- A strong cue must lead into the number (same line, within 30 characters, no digit, negative cue or contact word such as `ติดต่อ`, `contact`, `call` between) for: unusual candidates, and phone-shaped candidates (inside a `PHONE` match; otherwise it stays `PHONE`)
- Never an account: a number right after `+`, or stuck to two capital letters that do not end an account cue

## SECRET
- Keys, not preceded by `A-Za-z0-9_-`: `AKIA`/`ASIA` + 16 upper-case alphanumerics; `sk-` and `sk-proj-` + 20-200; `sk_live_`, `sk_test_`, `rk_live_` + 16-99; `ghp_`, `gho_`, `ghu_`, `ghs_`, `ghr_` + 36-255; `github_pat_` + 22-255
- Placeholder keys are not secrets. Checked on the body after the prefix, case-insensitive: contains `example`, `dummy`, `changeme`, `placeholder`, `your`, `sample`, `fake`, `redacted`, `test` or `xxxx`; or one character 6+ times in a row; or 16+ characters with at most 4 distinct
- Private key: `-----BEGIN ... PRIVATE KEY-----` through the next `END ... PRIVATE KEY` line of any kind; unterminated runs to end of text
- Connection strings: `postgres`, `postgresql`, `mysql`, `mongodb`, `mongodb+srv`, `redis`, `amqp` with `user:password@host` (user may be empty; password 1-128 of `A-Za-z0-9._~%!$&*+,;=-`). Trailing `.,;:!?)` is not in the span
- A connection string is exempt only when its whole password is `password`, `passwd`, `changeme`, `example` or `dummy`, case-insensitive (D-19, B-24). Every other password is a secret, including ones that contain those words (`YOUR_PASSWORD`, `example1`), repeated characters (`xxxxxxxx`) and weak ones (`123456`, `secret`, `pass`). The key placeholder rule above does not apply to passwords

## Public keys (V-5, `public_key.py`)
A `PUBLIC KEY` block or SSH key never suppresses `SECRET`, `CREDIT_CARD`, `THAI_ID`, `PHONE` or `BANK_ACCOUNT`. Only `EMAIL` is dropped, and only inside a structurally valid SSH key line: `ssh-rsa`, `ssh-ed25519`, `ssh-dss`, `ecdsa-sha2-nistpNNN` or `sk-ssh-ed25519@openssh.com`, a space, a strict-base64 wire blob whose length-prefixed fields consume it exactly and whose first field names the algorithm, then an optional one-token comment (up to 100 characters). PEM public key blocks get no exclusion.

## Overlap resolution (`registry.py`, `merge_overlaps`, V-9)
Per-type rules above describe each detector's own match; a reported span can be a union of several.
1. Public key rule first: an email it drops takes no part in any union
2. A cluster is every detection that shares a code point, directly or through a chain of overlaps, of any types, including two of the same type. Spans that only touch stay separate
3. Each cluster becomes one detection from its earliest start to its latest end, so no matched part stays visible
4. Its type is the highest in the cluster by priority: `SECRET`, `CREDIT_CARD`, `THAI_ID`, `EMAIL`, `BANK_ACCOUNT`, `PHONE`. So a cluster with a `SECRET` or `CREDIT_CARD` stays `BLOCK`
5. Its confidence is the highest among the members of that type (D-47)
6. Result sorted by `start`, no overlaps, so masking never nests

## Deliberately not detected
Names, addresses, plates, organizations (NER), passport, PromptPay as a type, JWT and Bearer heuristics, generic `api_key=` assignments, zero-width or homoglyph obfuscation.
