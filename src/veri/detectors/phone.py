"""Thai mobile and landline numbers: local, +66 and 66 forms, Thai digits, area codes in parentheses.

An extension (ต่อ, ext, #) is not part of the span.
"""
from __future__ import annotations

import re

from .normalize import normalize
from .types import Detection, DetectionType

_S = r"[ .-]?"
_D3 = r"[0-9]{3}"
_D4 = r"[0-9]{4}"
_MOBILE_PREFIX = r"(?:\(0[689][0-9]\)|0[689][0-9])"
_LOCAL = (
    _MOBILE_PREFIX + _S + _D3 + _S + _D4
    + r"|(?:\(0[689]\)|0[689])[ .-]" + _D4 + _S + _D4
    + r"|(?:\(02\)|0[ .-]?2)" + _S + _D3 + _S + _D4
    + r"|(?:\(0[3-7][0-9]\)|0[3-7][0-9])" + _S + _D3 + _S + _D3
    + r"|(?:\(0[3-7]\)|0[3-7])[ .-]" + _D3 + r"[ .-]" + _D4
)
_UNEVEN_MOBILE = r"[689](?:(?:[ .-](?=[0-9]{3}))?[0-9]){8}"
_NATIONAL = (
    r"[689](?:[0-9]" + _S + _D3 + r"|[ .-]" + _D4 + r")" + _S + _D4
    + r"|2" + _S + _D3 + _S + _D4
    + r"|[3-7][0-9]" + _S + _D3 + _S + _D3
    + r"|[3-7][ .-]" + _D3 + r"[ .-]" + _D4
    + r"|" + _UNEVEN_MOBILE
)
_INTL = (
    r"(?:\(\+66\)|\+66|66)" + _S + r"(?:(?:\(0\)|0)" + _S + r")?(?:" + _NATIONAL + ")"
)
_RE = re.compile(r"(?<![0-9])(?:" + _INTL + "|" + _LOCAL + r")(?![0-9])")
CONFIDENCE = 0.90


class PhoneDetector:
    type = DetectionType.PHONE

    def scan(self, text: str) -> list[Detection]:
        norm = normalize(text)
        return [
            Detection(self.type, m.start(), m.end(), CONFIDENCE)
            for m in _RE.finditer(norm)
        ]
