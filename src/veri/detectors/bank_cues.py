"""Words around a number that say whether it is a bank account."""
from __future__ import annotations

import re

_STRONG = re.compile(
    "บัญชี?|ธนาคาร|บ/ช|บช\\.|(?<![ก-๙])บช(?![ก-๙])|"
    r"(?<![a-z])(?:bank[ -]?)?(?:accounts?|acount|accnt|acct|acnt|a/c)"
    r"(?:no|number)?(?![a-z])|(?<![a-z])bank(?![a-z])",
    re.IGNORECASE,
)
_BANK_NAME = (
    r"กสิกร(?:ไทย)?|ไทยพาณิชย์|กรุงเทพ|กรุงไทย|ทหารไทย|ออมสิน|กรุงศรี|ธ\.?ก\.?ส|"
    r"krungsri|kbank|(?-i:(?<![A-Za-z])BAY(?![A-Za-z]))|"
    r"(?<![a-z])(?:scb|ktb|bbl|ttb|gsb|baac|uob|cimb|tisco|lh)(?![a-z])"
)
_TRANSFER_DESTINATION = re.compile(
    rf"โอน(?:เงิน)?เข้า[ \t]*(?:{_BANK_NAME})[ \t:]*\Z", re.IGNORECASE
)
_WEAK = re.compile(
    rf"{_BANK_NAME}|โอน|ชำระ|ยอดเข้า|พร้อมเพย์|transfer|deposit|(?<![a-z])wire(?![a-z])",
    re.IGNORECASE,
)
_NEGATIVE = re.compile(
    "พัสดุ|ใบเสร็จ|ใบแจ้งหนี้|ใบกำกับ|ออเดอร์|คำสั่งซื้อ|ตั๋ว|บาร์โค้ด|ซีเรียล|เบอร์|โทร|มือถือ|ผู้ป่วย|"
    "(?:เลข|รหัส)(?:ที่)?(?:อ้างอิง|ธุรกรรม)|"
    "(?<![a-z])(?:tracking|parcel|receipt|invoice|order|ticket|barcode|serial|sku|shipment|"
    "telephone|phone|mobile|reference|transaction (?:id|no|number))|"
    "(?<![a-z])(?:hn|ems|tel|po|ref|case|kerry|flash|awb)(?![a-z])",
    re.IGNORECASE,
)
_CONTACT = re.compile("ติดต่อ|(?<![a-z])(?:contact|call|reach|reachable)(?![a-z])", re.IGNORECASE)
_ENDS_IN_CAPITALS = re.compile("[A-Z]{2}$")
BEFORE = 60
AFTER = 40
INTRODUCES = 30


def windows(text: str, start: int, end: int) -> tuple[str, str]:
    """Text around the number, cut at paragraph breaks."""
    before = text[max(0, start - BEFORE) : start].rsplit("\n\n", 1)[-1]
    after = text[end : end + AFTER].split("\n\n", 1)[0]
    return before, after


def _nearest(pattern: re.Pattern[str], before: str, after: str) -> tuple[int, int] | None:
    """(gap, side) of the closest hit; side 0 is before the number, 1 after it."""
    hits = [(len(before) - m.end(), 0) for m in pattern.finditer(before)]
    m = pattern.search(after)
    if m:
        hits.append((m.start(), 1))
    return min(hits, default=None)


def _lead_in(before: str) -> str:
    """Text on the number's own line, after any earlier number."""
    return re.split("[0-9\n]", before)[-1]


def _gap_after_last(pattern: re.Pattern[str], lead_in: str) -> str | None:
    ends = [m.end() for m in pattern.finditer(lead_in)]
    if not ends or len(lead_in) - ends[-1] > INTRODUCES:
        return None
    return lead_in[ends[-1] :]


def strong_cue_introduces(before: str) -> bool:
    """A strong cue leads into the number with no phone or other cue in between."""
    lead_in = _lead_in(before)
    if _TRANSFER_DESTINATION.search(lead_in[-INTRODUCES:]):
        return True
    gap = _gap_after_last(_STRONG, lead_in)
    return gap is not None and not _NEGATIVE.search(gap) and not _CONTACT.search(gap)


def is_glued_identifier(before: str) -> bool:
    """Digits stuck to capitals that are not an account keyword, such as a tracking code."""
    if not _ENDS_IN_CAPITALS.search(before):
        return False
    return not any(
        m.end() == len(before) for pattern in (_STRONG, _WEAK) for m in pattern.finditer(before)
    )


def has_account_context(before: str, after: str) -> bool:
    """An account cue is nearby and no non-account cue is closer."""
    cues = [c for c in (_nearest(_STRONG, before, after), _nearest(_WEAK, before, after)) if c]
    if not cues:
        return False
    lead_in = _lead_in(before)
    introduced = any(_gap_after_last(p, lead_in) is not None for p in (_STRONG, _WEAK))
    negative = _nearest(_NEGATIVE, before, "" if introduced else after)
    return negative is None or min(cues) <= negative
