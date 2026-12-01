"""Email addresses: ASCII local part, dotted domain, alphabetic TLD.

user@host:path (git SSH remotes) and URL userinfo (scheme://user:pass@host) are not emails.
"""
from __future__ import annotations

import re

from .types import Detection, DetectionType

_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]{1,64}@"
    r"(?:[A-Za-z0-9-]{1,63}\.){1,8}[A-Za-z]{2,24}(?![A-Za-z0-9-])"
)
_SCP_PATH = re.compile(r":[A-Za-z0-9_~/.-]")
_LOOKBACK = 200
CONFIDENCE = 0.95


def _is_scp_remote(text: str, end: int) -> bool:
    return _SCP_PATH.match(text, end) is not None


def _is_url_userinfo(text: str, start: int) -> bool:
    prefix = text[max(0, start - _LOOKBACK) : start]
    token = re.split(r"\s", prefix)[-1]
    return "://" in token


class EmailDetector:
    type = DetectionType.EMAIL

    def scan(self, text: str) -> list[Detection]:
        return [
            Detection(self.type, m.start(), m.end(), CONFIDENCE)
            for m in _RE.finditer(text)
            if not _is_scp_remote(text, m.end()) and not _is_url_userinfo(text, m.start())
        ]
