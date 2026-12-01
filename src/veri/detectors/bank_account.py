"""Bank accounts: 10-12 digits in common groupings, only with account context nearby.

Context is an account keyword (strong: account words and common misspellings, bank;
weak: bank short names, transfer verbs, PromptPay) within a bounded window before or
after the number. A closer non-account cue (parcel, order, ticket, receipt, invoice,
reference, HN, phone) wins, so reference numbers stay negative; one that follows the
number is ignored when an account cue introduces it. A phone-shaped number is an account
only when a strong cue introduces it. Unusual groupings also need that strong cue.
"""
from __future__ import annotations

import re

from . import bank_cues
from .normalize import normalize
from .phone import PhoneDetector
from .types import Detection, DetectionType

_GROUPINGS = [(3, 1, 5, 1), (3, 3, 4), (4, 4, 4), (3, 6, 1), (4, 6), (3, 7), (1, 4, 5, 1), (2, 4, 4)]
_CARD_LIKE = (4, 4, 4)


def _grouped(groups: tuple[int, ...]) -> re.Pattern[str]:
    parts: list[str] = []
    for i, n in enumerate(groups):
        parts.append("[0-9]{%d}" % n)
        if i < len(groups) - 1:
            parts.append("(?P<s>[- ])" if i == 0 else "(?P=s)")
    return re.compile("(?<![0-9])" + "".join(parts) + "(?![0-9])")


_NUMBER_PATTERNS = [(None, re.compile("(?<![0-9])[0-9]{10,12}(?![0-9])"))] + [
    (g, _grouped(g)) for g in _GROUPINGS
]
_ANY_GROUPING = re.compile(
    "(?<![0-9])[0-9]{3,9}(?P<s>[- ])[0-9]{3,9}(?:(?P=s)[0-9]{3,9}){0,2}(?![0-9])"
)
_BLOCK_BEFORE = re.compile("(?<![0-9])[0-9]{4}[- ]$")
_BLOCK_AFTER = re.compile("[- ][0-9]{4}(?![0-9])")
CONFIDENCE = 0.80


def _continues_in_blocks(text: str, m: re.Match[str]) -> bool:
    """True when a 4-4-4 match is part of a longer chain of 4-digit blocks."""
    sep = m["s"]
    before = _BLOCK_BEFORE.search(text, max(0, m.start() - 6), m.start())
    after = _BLOCK_AFTER.match(text, m.end())
    return bool(before and before.group()[-1] == sep) or bool(after and after.group()[0] == sep)


def _candidate_spans(text: str) -> tuple[set[tuple[int, int]], set[tuple[int, int]]]:
    """(common groupings, spans that need a strong cue: unusual groups or longer block chains)."""
    common: set[tuple[int, int]] = set()
    strong_only = {
        m.span()
        for m in _ANY_GROUPING.finditer(text)
        if 10 <= sum(c.isdigit() for c in m.group()) <= 12
    }
    for groups, pattern in _NUMBER_PATTERNS:
        for m in pattern.finditer(text):
            in_blocks = groups == _CARD_LIKE and _continues_in_blocks(text, m)
            (strong_only if in_blocks else common).add(m.span())
    return common, strong_only - common


def _is_phone_shaped(phones: list[Detection], start: int, end: int) -> bool:
    return any(p.start <= start and end <= p.end for p in phones)


class BankAccountDetector:
    type = DetectionType.BANK_ACCOUNT

    def scan(self, text: str) -> list[Detection]:
        norm = normalize(text)
        common, strong_only = _candidate_spans(norm)
        phones = PhoneDetector().scan(text)
        found: list[Detection] = []
        for start, end in sorted(common | strong_only):
            before, after = bank_cues.windows(norm, start, end)
            if before.endswith("+") or bank_cues.is_glued_identifier(before):
                continue
            if (start, end) in strong_only or _is_phone_shaped(phones, start, end):
                is_account = bank_cues.strong_cue_introduces(before)
            else:
                is_account = bank_cues.has_account_context(before, after)
            if is_account:
                found.append(Detection(self.type, start, end, CONFIDENCE))
        return found
