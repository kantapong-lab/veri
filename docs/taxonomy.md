# VERI threat taxonomy (Phase 1, Layer 1 regex detectors)

Scope: six types found by `veri.detectors`. Names, addresses, plates, organizations (NER), passport, PromptPay, JWT/Bearer heuristics, generic `api_key=` assignments and zero-width or homoglyph obfuscation are not detected in Phase 1.

Sources of truth: detector rules in `docs/adr/0002-phase1-stack-and-detector-architecture.md` and the modules under `src/veri/detectors/`, actions in ADR 0001 (`docs/adr/0001-phase1-mvp-scope-and-profile-actions.md`). All examples are fake.

| id | severity | PDPA relevance | example | validator | `monitor` action | `strict_pdpa` action |
|---|---|---|---|---|---|---|
| `THAI_ID` | high | Personal identifier of a natural person (PDPA B.E. 2562 s.6 personal data); a leak enables identity fraud. Legal classification beyond "personal data" needs counsel review | `1-1001-00012-34-2`, `๑๑๐๐๑๐๐๐๑๒๓๔๒` | 13 digits (groups 1-4-5-2-1, single `-` or space, Arabic or Thai digits) and mod-11 checksum | `LOG_ONLY` | `MASK` |
| `PHONE` | medium | Contact data that identifies a person (s.6 personal data) | `081-234-5678`, `+66 81 234 5678`, `02-123-4567` | prefix and digit count: mobile `0[689]` + 8 digits, landline `02` + 7 or `0[3-7]` + 7 digits, `+66`/`66` for the leading `0`; not part of a longer number | `LOG_ONLY` | `MASK` |
| `EMAIL` | medium | Contact data that identifies a person (s.6 personal data) | `somchai@example.com` | ASCII local part, dotted domain, TLD of 2 or more letters; a bare `@` is not an email | `LOG_ONLY` | `MASK` |
| `CREDIT_CARD` | high | Financial data; personal data when tied to a holder; PCI DSS also applies to card numbers outside PDPA | `4111 1111 1111 1111` | 13-19 digits, single space or `-` between groups, Luhn checksum. A 13-digit number that also passes the Thai ID checksum is left to `THAI_ID` | `LOG_ONLY` | `BLOCK` |
| `BANK_ACCOUNT` | high | Financial data that identifies an account holder (s.6 personal data) | `บัญชี 123-4-56789-0` | 10-12 digits, only with a keyword within 40 characters before or 20 after on the same line (`บัญชี`, `ธนาคาร`, `account`, `acct`, `a/c`; typos are not keywords). Span is the number only | `LOG_ONLY` | `MASK` |
| `SECRET` | critical | Not personal data by itself; an exposed credential enables access to systems that hold personal data (a security-safeguard duty under PDPA s.37) | `AKIA` + 16 characters, `sk-proj-...`, `ghp_...`, `postgres://user:pw@host/db`, private key block | known prefix and length (AWS, OpenAI, Stripe, GitHub), PEM private key block to its `END` line, connection string with user and password | `LOG_ONLY` | `BLOCK` |

## Actions

- `MASK`: replace each span with a reversible placeholder such as `[THAI_ID_1]`; `mask_map` restores the original.
- `BLOCK`: `sanitized_text` is empty; blocked content is never forwarded.
- `LOG_ONLY`: text unchanged. Under `monitor` the top-level `action` still reports what `strict_pdpa` would return.
- `ALLOW`: nothing detected.
- Overall action is the most severe across detections: `BLOCK` over `MASK` over `LOG_ONLY` over `ALLOW`.

## Overlap priority

`SECRET`, `CREDIT_CARD`, `THAI_ID`, `EMAIL`, `BANK_ACCOUNT`, `PHONE` (highest first). A lower-priority span that overlaps a kept one is dropped, so masking never nests.

## Known limitations (Phase 1)

- A password in a URL such as `https://user:pass@example.com` is read as an email (`pass@example.com`) unless the URL is a listed connection-string scheme.
- A card number written with groups shorter than 3 digits (except the last) is not detected.
- Keywords for `BANK_ACCOUNT` are matched as substrings, so `accounts` and `account_no` also count.
- Spans are Unicode code points; UTF-16 clients must convert.
