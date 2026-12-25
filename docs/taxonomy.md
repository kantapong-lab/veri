# VERI threat taxonomy

The guard detects Thai personal and financial data, secrets, and configured internal infrastructure identifiers. The Thai person-name model is optional. Bare JWTs without a credential field or a supported authorization scheme are outside the contextual credential detector's coverage.

Sources of truth: detector rules in `docs/adr/0002-phase1-stack-and-detector-architecture.md` and the modules under `src/veri/detectors/`, actions in ADR 0001 (`docs/adr/0001-phase1-mvp-scope-and-profile-actions.md`). All examples are fake.

| id | severity | PDPA relevance | example | validator | `monitor` action | `strict_pdpa` action |
|---|---|---|---|---|---|---|
| `THAI_ID` | high | Personal identifier of a natural person (PDPA B.E. 2562 s.6 personal data); a leak enables identity fraud. Legal classification beyond "personal data" needs counsel review | `1-1001-00012-34-2`, `๑๑๐๐๑๐๐๐๑๒๓๔๒` | 13 digits (Arabic or Thai) and mod-11 checksum, in either of two forms. Groups 1-4-5-2-1 with an optional single `-` or space. Or any other grouping on one line, joined by runs of space, `-` or `.`, when the whole digit chain is exactly 13 digits and does not start with `0`; no part of a longer chain is taken | `LOG_ONLY` | `MASK` |
| `PHONE` | medium | Contact data that identifies a person (s.6 personal data) | `081-234-5678`, `+66 (0) 81 234 5678`, `(02) 123-4567`, `๐๘๑ ๒๓๔ ๕๖๗๘` | prefix and digit count: mobile `0[689]` + 8 digits, landline `02` + 7 or `0[3-7]x` + 6 digits (also written `0X-XXX-XXXX` with separators); `+66`, `(+66)` or `66` (optional `(0)`) for the leading `0`, after which a mobile may be grouped unevenly (groups of 3 or more digits); separators space, `.`, `-`; area code may be in parentheses; Thai digits; not part of a longer number. An extension (`ต่อ`, `ext`, `#`) is not part of the span | `LOG_ONLY` | `MASK` |
| `EMAIL` | medium | Contact data that identifies a person (s.6 personal data) | `somchai@example.com` | ASCII local part, dotted domain, TLD of 2 or more letters; a bare `@` is not an email. Not emails: `user@host:path` where the path starts with `/` or `~`, contains `/` or ends in `.git` (git SSH remote); URL userinfo (no `/ ? # " ' , < >` between `://` and the match); `@handle`; any address inside a structurally valid SSH public key line (algorithm name or comment) | `LOG_ONLY` | `MASK` |
| `CREDIT_CARD` | high | Financial data; personal data when tied to a holder; PCI DSS also applies to card numbers outside PDPA | `4111 1111 1111 1111` | 13-19 digits, single space or `-` between groups, every group but the last 3 or more digits, Luhn checksum. A number starting with `0` (Arabic or Thai digit) is never a card, at any length. A 13-digit number that passes the Thai ID checksum is never a card (it is `THAI_ID`); one that fails it is judged by the same card conditions as 14-19 digits | `LOG_ONLY` | `BLOCK` |
| `BANK_ACCOUNT` | high | Financial data that identifies an account holder (s.6 personal data) | `บัญชี 123-4-56789-0` | 10-12 digits (contiguous or grouped 3-1-5-1, 3-3-4, 4-4-4 and similar with one separator kind) with account context within 60 characters before or 40 after (paragraph breaks cut the window): strong keywords (`บัญชี`, `บช.`, `ธนาคาร`, `account`, `acct`, `a/c`, `บ/ช` and misspellings such as `acount`, `accnt`, `เลขที่บัญช`) or weak ones (bank names and short names including `ธกส` and upper-case `BAY`, transfer verbs `โอน`, `ชำระ`, `ยอดเข้า`, `พร้อมเพย์`). A closer parcel, order, ticket, receipt, invoice, reference-number, HN or phone cue wins, except that a cue after the number is ignored when an account cue leads into it on the same line. A strong cue must lead into the number (same line, within 30 characters, no digit, phone, contact or reference cue between) for: phone-shaped numbers (otherwise `PHONE`), other groupings of 2-4 groups of 3-9 digits, and a 4-4-4 run inside a longer chain of 4-digit blocks. A number after `+`, or stuck to two capital letters that are not an account keyword, is not an account. Span is the number only | `LOG_ONLY` | `MASK` |
| `SECRET` | critical | Not personal data by itself; an exposed credential enables access to systems that hold personal data (a security-safeguard duty under PDPA s.37) | `AKIA` + 16 characters, `sk-proj-...`, `ghp_...`, `postgres://user:pw@host/db`, private key block | known prefix and length (AWS, OpenAI, Stripe, GitHub), PEM private key block to its `END` line, connection string with user and password. Placeholder API keys (x-runs, repeated-character bodies, `your`, `example`, `dummy`, `changeme`, `test` markers) are not secrets. A connection string is exempt only when its whole password is `password`, `passwd`, `changeme`, `example` or `dummy` (any case); a password that merely contains such a word (`YOUR_PASSWORD`) or repeats one character (`xxxxxxxx`) is a secret. A public key is not itself a secret, but a `PUBLIC KEY` block or SSH key never suppresses `SECRET`, `CREDIT_CARD`, `THAI_ID`, `PHONE` or `BANK_ACCOUNT` matches; only `EMAIL` is suppressed, inside a structurally valid SSH public key line | `LOG_ONLY` | `BLOCK` |
| `PERSON_NAME` | medium | Personal identifier | `สมชาย` | Optional Thai name model with exact text spans | `LOG_ONLY` | `MASK` |
| `INTERNAL_HOST` | high | May disclose private infrastructure | `https://db.corp.example:8443/admin` | Host equals a name in `VERI_INTERNAL_DOMAINS` or is a subdomain of one | `LOG_ONLY` | `MASK` |
| `PRIVATE_IP` | high | May disclose private infrastructure | `10.24.18.7`, `172.20.14.0/24`, `fd12:3456:789a::/48` | Valid literal or CIDR entirely within an RFC 1918 private IPv4, IPv4-mapped private, or IPv6 unique-local range | `LOG_ONLY` | `MASK` |
| `FIREWALL_POLICY` | high | May disclose internal access policy | `rule=staging source=workers destination=build action=deny` | Named JSON or key-value rule with an action and scope, or scoped rule change in a change ticket. Evaluated in `monitor`. | `LOG_ONLY` | `ALLOW` |
| `SECURITY_FINDING` | high | May disclose reported weaknesses on internal systems | `Security ticket SEC-42: obsolete TLS policy on reports.corp.example` | A scanner record or security ticket that associates finding evidence with a detected internal hostname or private IP. Evaluated in `monitor`. | `LOG_ONLY` | `ALLOW` |

`SECRET` also covers credentials in Basic and Bearer authorization headers, cookies, and explicit config assignments. These rules report the credential value span.

## Actions

- `MASK`: replace each span with a reversible placeholder such as `[THAI_ID_1]`; `mask_map` restores the original.
- `BLOCK`: `sanitized_text` is empty; blocked content is never forwarded.
- `LOG_ONLY`: text unchanged. Under `monitor` the top-level `action` still reports what `strict_pdpa` would return.
- `ALLOW`: nothing detected.
- Overall action is the most severe across detections: `BLOCK` over `MASK` over `LOG_ONLY` over `ALLOW`.

## Overlap priority

Matches that overlap, directly or through a chain of overlaps, become one detection over the union of their spans, so no matched part stays visible and masking never nests. This applies to every type, including two matches of the same type. Spans that only touch are not merged. An `EMAIL` suppressed inside an SSH public key line is removed before the union.

The union takes the highest-priority type it contains. The order from highest priority is `SECRET`, `CREDIT_CARD`, `INTERNAL_HOST`, `PRIVATE_IP`, `THAI_ID`, `EMAIL`, `BANK_ACCOUNT`, `PHONE`, `PERSON_NAME`, `FIREWALL_POLICY`, then `SECURITY_FINDING`. A union containing a `SECRET` or `CREDIT_CARD` match therefore stays `BLOCK`.

## Known limitations (Phase 1)

- Spans are Unicode code points; UTF-16 clients must convert.
- A card number written with groups shorter than 3 digits (except the last) is not detected.
- A Thai ID in a grouping other than 1-4-5-2-1 is missed when another number joins its chain through spaces, `-` or `.` (for example a list number before it, or a count after it).
- Unrelated numbers that form a 13-digit chain and pass the Thai ID checksum (about 1 in 10) are reported as `THAI_ID`: dotted or spaced identifiers, a date followed by a time, or a phone or account number next to another number.
- Because overlapping matches are merged (see Overlap priority), a reported span can be longer than a value of its type, and the lower-priority types inside it are not reported separately. Examples: a whole address whose local part is an ID is one `THAI_ID`, and a phone number running into an address is one `EMAIL`.
- A 13-digit number that does not start with `0`, fails the Thai ID checksum but passes Luhn (about 1 in 10 barcodes, millisecond timestamps or similar numbers) is reported as `CREDIT_CARD`. This also applies to adjacent number groups that add up to 13 digits. Phone numbers written with `+66` or `66` followed by more digits can match the same way.
- The leading-`0` rule applies to the first digit of a card candidate, and a candidate can begin at a later group. So a grouped `0X` phone followed by enough digit groups to reach 13 digits from its second group (for example `081-234-5678 005 007` or `02-123-4567 000009`) can still yield a `CREDIT_CARD` match starting at that group. Its union with the `PHONE` match is reported as `CREDIT_CARD` from the start of the phone number, so the action is `BLOCK` and the `PHONE` is not reported separately.
- A phone number written together with extra digits as one unseparated run is not reported as `PHONE`.
- A real public key may be partly masked when its base64 text matches a detector.
- A phone-shaped number after only a weak bank cue (for example `พร้อมเพย์`) is treated as a phone, not a bank account. A phrase such as `account manager` before a phone number still reads as a bank account.
- An address followed by `:` and a path-like string (containing `/`) is read as an SCP remote, not an email.
- Account keywords are matched as substrings, so `accounts` and `account_no` also count.
