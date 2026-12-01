"""Email addresses: ASCII local part, dotted domain, alphabetic TLD."""
from __future__ import annotations

import re

from .types import Detection, DetectionType

_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@"
    r"(?:[A-Za-z0-9-]{1,63}\.){1,8}[A-Za-z]{2,24}(?![A-Za-z0-9-])"
)
CONFIDENCE = 0.95


class EmailDetector:
    type = DetectionType.EMAIL

    def scan(self, text: str) -> list[Detection]:
        return [
            Detection(self.type, m.start(), m.end(), CONFIDENCE)
            for m in _RE.finditer(text)
        ]
