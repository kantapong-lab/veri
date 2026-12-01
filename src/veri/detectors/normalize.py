"""Length-preserving normalization so offsets never shift."""
from __future__ import annotations

_THAI_DIGITS = "๐๑๒๓๔๕๖๗๘๙"
_TABLE = str.maketrans(_THAI_DIGITS, "0123456789")


def normalize(text: str) -> str:
    """Map Thai digits to Arabic 1:1. Result has the same length as the input."""
    return text.translate(_TABLE)


def luhn_ok(digits: str) -> bool:
    total = 0
    for i, ch in enumerate(reversed(digits)):
        d = ord(ch) - 48
        if i % 2 == 1:
            d *= 2
            if d > 9:
                d -= 9
        total += d
    return total % 10 == 0
