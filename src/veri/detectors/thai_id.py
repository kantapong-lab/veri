"""Thai national ID: 13 digits with a mod-11 checksum, found in two passes.

The first pass matches the printed 1-4-5-2-1 grouping with an optional single
space or dash. The second takes each whole chain of digit groups on one line,
joined by any run of spaces, dashes or dots, and accepts it when the chain has
exactly 13 digits and does not start with 0.
"""
from __future__ import annotations

import re

from .normalize import normalize
from .types import Detection, DetectionType

_RE = re.compile(
    r"(?<![0-9])[0-9][- ]?[0-9]{4}[- ]?[0-9]{5}[- ]?[0-9]{2}[- ]?[0-9](?![0-9])"
)
_CHAIN = re.compile(r"[0-9]+(?:[ .\-]+[0-9]+)*")
_SEPARATORS = str.maketrans("", "", " .-")
CONFIDENCE = 0.99


def checksum_ok(digits: str) -> bool:
    """digits: exactly 13 ASCII digits."""
    if len(digits) != 13:
        return False
    s = sum(int(digits[i]) * (13 - i) for i in range(12))
    return (11 - s % 11) % 10 == int(digits[12])


def _digits(grouped: str) -> str:
    """Remove the group separators from a matched number."""
    return grouped.translate(_SEPARATORS)


def _chain_is_id(chain: str) -> bool:
    """Whether a whole digit chain is an ID under the second pass."""
    return not chain.startswith("0") and checksum_ok(_digits(chain))


def _first_pass_spans(norm: str) -> set[tuple[int, int]]:
    """Spans of IDs in the printed grouping, in normalized text."""
    return {m.span() for m in _RE.finditer(norm) if checksum_ok(_digits(m.group()))}


def _second_pass_spans(norm: str) -> set[tuple[int, int]]:
    """Spans of whole digit chains that are IDs, in normalized text."""
    return {m.span() for m in _CHAIN.finditer(norm) if _chain_is_id(m.group())}


def regrouped_spans(text: str) -> set[tuple[int, int]]:
    """Spans of IDs that only the second pass finds."""
    norm = normalize(text)
    return _second_pass_spans(norm) - _first_pass_spans(norm)


class ThaiIdDetector:
    type = DetectionType.THAI_ID

    def scan(self, text: str) -> list[Detection]:
        norm = normalize(text)
        spans = _first_pass_spans(norm) | _second_pass_spans(norm)
        return [
            Detection(self.type, start, end, CONFIDENCE) for start, end in sorted(spans)
        ]
