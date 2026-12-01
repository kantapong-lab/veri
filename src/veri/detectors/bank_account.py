"""Bank accounts: 10-12 digits in common groupings, only with account context nearby.

Context is an account keyword (strong: account words and common misspellings, bank;
weak: bank short names, transfer verbs, PromptPay) within a bounded window before or
after the number. A closer non-account cue (parcel, order, ticket, receipt, invoice,
HN, phone) wins, so reference numbers stay negative.
"""
from __future__ import annotations

import re

from .normalize import normalize
from .phone import PhoneDetector
from .types import Detection, DetectionType

_GROUPINGS = [(3, 1, 5, 1), (3, 3, 4), (4, 4, 4), (3, 6, 1), (4, 6), (3, 7), (1, 4, 5, 1), (2, 4, 4)]


def _grouped(groups: tuple[int, ...]) -> re.Pattern[str]:
    parts: list[str] = []
    for i, n in enumerate(groups):
        parts.append("[0-9]{%d}" % n)
        if i < len(groups) - 1:
            parts.append("(?P<s>[- ])" if i == 0 else "(?P=s)")
    return re.compile("(?<![0-9])" + "".join(parts) + "(?![0-9])")


_NUMBER_PATTERNS = [re.compile("(?<![0-9])[0-9]{10,12}(?![0-9])")] + [_grouped(g) for g in _GROUPINGS]

_STRONG = re.compile(
    "บัญช|ธนาคาร|บ/ช|account|acount|accnt|acct|acnt|a/c|(?<![a-z])bank(?![a-z])",
    re.IGNORECASE,
)
_WEAK = re.compile(
    "กสิกร|ไทยพาณิชย์|กรุงเทพ|กรุงไทย|ทหารไทย|ออมสิน|กรุงศรี|ธ\\.ก\\.ส|โอน|ชำระ|ยอดเข้า|พร้อมเพย์|"
    "krungsri|kbank|transfer|deposit|(?<![a-z])(?:scb|ktb|bbl|ttb|gsb|baac|uob|cimb|tisco|lh|wire)(?![a-z])",
    re.IGNORECASE,
)
_NEGATIVE = re.compile(
    "พัสดุ|ใบเสร็จ|ใบแจ้งหนี้|ใบกำกับ|ออเดอร์|คำสั่งซื้อ|ตั๋ว|บาร์โค้ด|ซีเรียล|เบอร์|โทร|มือถือ|ผู้ป่วย|"
    "tracking|parcel|receipt|invoice|order|ticket|barcode|serial|sku|shipment|phone|mobile|"
    "(?<![a-z])(?:hn|ems|tel|po|case|kerry|flash|awb)(?![a-z])",
    re.IGNORECASE,
)
BEFORE = 60
AFTER = 40
CONFIDENCE = 0.80


def _nearest(pattern: re.Pattern[str], before: str, after: str) -> tuple[int, int] | None:
    """(gap, side) of the closest hit; side 0 is before the number, 1 after it."""
    best: tuple[int, int] | None = None
    for m in pattern.finditer(before):
        hit = (len(before) - m.end(), 0)
        best = hit if best is None else min(best, hit)
    m = pattern.search(after)
    if m:
        hit = (m.start(), 1)
        best = hit if best is None else min(best, hit)
    return best


def _is_phone_shaped(phones: list[Detection], start: int, end: int) -> bool:
    return any(p.start <= start and end <= p.end for p in phones)


def _has_context(text: str, start: int, end: int, phone_shaped: bool) -> bool:
    before = text[max(0, start - BEFORE) : start]
    cut = before.rfind("\n\n")
    if cut != -1:
        before = before[cut + 2 :]
    after = text[end : end + AFTER]
    cut = after.find("\n\n")
    if cut != -1:
        after = after[:cut]
    strong = _nearest(_STRONG, before, after)
    weak = _nearest(_WEAK, before, after)
    if strong is None and weak is None:
        return False
    if strong is None and phone_shaped:
        return False
    nearest = min(d for d in (strong, weak) if d is not None)
    negative = _nearest(_NEGATIVE, before, after)
    return negative is None or nearest <= negative


class BankAccountDetector:
    type = DetectionType.BANK_ACCOUNT

    def scan(self, text: str) -> list[Detection]:
        norm = normalize(text)
        spans: set[tuple[int, int]] = set()
        for pattern in _NUMBER_PATTERNS:
            spans.update((m.start(), m.end()) for m in pattern.finditer(norm))
        phones = PhoneDetector().scan(text)
        return [
            Detection(self.type, s, e, CONFIDENCE)
            for s, e in sorted(spans)
            if _has_context(norm, s, e, _is_phone_shaped(phones, s, e))
        ]
