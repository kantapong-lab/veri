"""Bank accounts: 10-12 digits, only with a context keyword nearby."""
from __future__ import annotations

import re

from .normalize import normalize
from .types import Detection, DetectionType

_RE = re.compile(r"(?<![0-9])[0-9](?:[- ]?[0-9]){9,11}(?![0-9])")
_KEYWORDS = ("บัญชี", "ธนาคาร", "account", "acct", "a/c")
BEFORE = 40
AFTER = 20
CONFIDENCE = 0.80


def _has_keyword(text: str, start: int, end: int) -> bool:
    before = text[max(0, start - BEFORE) : start]
    before = before[before.rfind("\n") + 1 :]
    after = text[end : end + AFTER]
    nl = after.find("\n")
    if nl != -1:
        after = after[:nl]
    window = (before + " " + after).lower()
    return any(k in window for k in _KEYWORDS)


class BankAccountDetector:
    type = DetectionType.BANK_ACCOUNT

    def scan(self, text: str) -> list[Detection]:
        norm = normalize(text)
        return [
            Detection(self.type, m.start(), m.end(), CONFIDENCE)
            for m in _RE.finditer(norm)
            if _has_keyword(norm, m.start(), m.end())
        ]
