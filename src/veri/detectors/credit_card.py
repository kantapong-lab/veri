"""Credit cards: 13-19 digits, optional single space or dash between groups, Luhn.

Works on maximal digit runs. A candidate is a chain of runs joined by exactly one
space or dash; every run except the last has at least 3 digits (keeps the search
linear: at most 6 runs per candidate, and stops two adjacent numbers from
fusing into one match). Longest Luhn-valid candidate wins. A candidate whose
first digit is 0 is never a card, whatever its length.
"""
from __future__ import annotations

import re

from .normalize import luhn_ok, normalize
from .thai_id import checksum_ok as thai_id_checksum_ok
from .types import Detection, DetectionType

_RUN = re.compile(r"[0-9]+")
_EXPIRY = re.compile(r"(?:0?[1-9]|1[0-2])/(?:[0-9]{4}|[0-9]{2})(?![0-9])")
CONFIDENCE = 0.97
MIN_DIGITS, MAX_DIGITS, MIN_INNER_RUN = 13, 19, 3


class CreditCardDetector:
    type = DetectionType.CREDIT_CARD

    def scan(self, text: str) -> list[Detection]:
        norm = normalize(text)
        runs = [(m.start(), m.end()) for m in _RUN.finditer(norm)]
        out: list[Detection] = []
        i = 0
        while i < len(runs):
            if norm[runs[i][0]] == "0":
                i += 1
                continue
            ends: list[tuple[int, int]] = []
            total = 0
            j = i
            while j < len(runs):
                if j > i:
                    prev_start, prev_end = runs[j - 1]
                    if (
                        runs[j][0] - prev_end != 1
                        or norm[prev_end] not in " -"
                        or prev_end - prev_start < MIN_INNER_RUN
                        or (total >= MIN_DIGITS and norm[prev_end] == " "
                            and _EXPIRY.match(norm, runs[j][0]))
                    ):
                        break
                total += runs[j][1] - runs[j][0]
                if total > MAX_DIGITS:
                    break
                ends.append((j, total))
                j += 1
            accepted = False
            for j, total in reversed(ends):
                if total < MIN_DIGITS:
                    break
                digits = "".join(norm[s:e] for s, e in runs[i : j + 1])
                if not luhn_ok(digits):
                    continue
                if total == 13 and thai_id_checksum_ok(digits):
                    continue
                out.append(Detection(self.type, runs[i][0], runs[j][1], CONFIDENCE))
                i = j + 1
                accepted = True
                break
            if not accepted:
                i += 1
        return out
