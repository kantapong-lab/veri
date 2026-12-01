"""Thai national ID: 13 digits, groups 1-4-5-2-1, mod-11 checksum."""
from __future__ import annotations

import re

from .normalize import normalize
from .types import Detection, DetectionType

_RE = re.compile(
    r"(?<![0-9])[0-9][- ]?[0-9]{4}[- ]?[0-9]{5}[- ]?[0-9]{2}[- ]?[0-9](?![0-9])"
)
CONFIDENCE = 0.99


def checksum_ok(digits: str) -> bool:
    """digits: exactly 13 ASCII digits."""
    if len(digits) != 13:
        return False
    s = sum(int(digits[i]) * (13 - i) for i in range(12))
    return (11 - s % 11) % 10 == int(digits[12])


class ThaiIdDetector:
    type = DetectionType.THAI_ID

    def scan(self, text: str) -> list[Detection]:
        norm = normalize(text)
        out = []
        for m in _RE.finditer(norm):
            digits = "".join(c for c in m.group() if c.isdigit())
            if checksum_ok(digits):
                out.append(Detection(self.type, m.start(), m.end(), CONFIDENCE))
        return out
