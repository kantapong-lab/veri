"""Thai mobile and landline numbers, local and +66 forms."""
from __future__ import annotations

import re

from .normalize import normalize
from .types import Detection, DetectionType

_S = r"[ .-]?"
_LOCAL = (
    r"0[689](?:[0-9]" + _S + r"[0-9]{3}|[ .-][0-9]{4})" + _S + r"[0-9]{4}"  # mobile
    r"|02" + _S + r"[0-9]{3}" + _S + r"[0-9]{4}"  # Bangkok landline
    r"|0[3-7][0-9]" + _S + r"[0-9]{3}" + _S + r"[0-9]{3}"  # provincial landline
)
_INTL = (
    r"(?:\+66|66)" + _S + r"(?:"
    r"[689](?:[0-9]" + _S + r"[0-9]{3}|[ .-][0-9]{4})" + _S + r"[0-9]{4}"
    r"|2" + _S + r"[0-9]{3}" + _S + r"[0-9]{4}"
    r"|[3-7][0-9]" + _S + r"[0-9]{3}" + _S + r"[0-9]{3}"
    r")"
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
