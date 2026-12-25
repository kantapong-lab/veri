"""Secrets: known-prefix API keys, private key blocks, connection strings."""
from __future__ import annotations

import re

from .credentials import credential_spans
from .types import Detection, DetectionType

_B = r"(?<![A-Za-z0-9_-])"
_KEY_PATTERNS = [
    re.compile(_B + r"(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9])"),
    re.compile(_B + r"sk-(?:proj-)?[A-Za-z0-9_-]{20,200}(?![A-Za-z0-9_-])"),
    re.compile(_B + r"(?:sk_live|sk_test|rk_live)_[A-Za-z0-9]{16,99}(?![A-Za-z0-9_])"),
    re.compile(_B + r"gh[pousr]_[A-Za-z0-9]{36,255}(?![A-Za-z0-9_])"),
    re.compile(_B + r"github_pat_[A-Za-z0-9_]{22,255}(?![A-Za-z0-9_])"),
]
_PEM_BEGIN = re.compile(r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----")
_PEM_END = re.compile(r"-----END [A-Z ]{0,30}PRIVATE KEY-----")
_CONN = re.compile(
    r"(?<![A-Za-z0-9+.-])(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://"
    r"[A-Za-z0-9._~%-]{0,64}:[A-Za-z0-9._~%!$&*+,;=-]{1,128}@"
    r"[A-Za-z0-9._~:/?#\[\]!$&()*+,;=%-]{1,255}"
)
_PREFIX = re.compile(r"(?:AKIA|ASIA|sk-proj-|sk-|sk_live_|sk_test_|rk_live_|gh[pousr]_|github_pat_)")
_REPEAT = re.compile(r"(.)\1{5,}")
_PLACEHOLDER_MARKERS = (
    "example", "dummy", "changeme", "placeholder", "your", "sample", "fake", "redacted", "test", "xxxx",
)
_PLACEHOLDER_PASSWORDS = {"password", "passwd", "changeme", "example", "dummy"}
_PASSWORD = re.compile(r"://[A-Za-z0-9._~%-]{0,64}:([A-Za-z0-9._~%!$&*+,;=-]{1,128})@")
_TRAILING = ".,;:!?)"
KEY_CONFIDENCE = 1.0
CONN_CONFIDENCE = 0.9


def _is_placeholder_body(body: str) -> bool:
    lowered = body.lower()
    if any(marker in lowered for marker in _PLACEHOLDER_MARKERS):
        return True
    if _REPEAT.search(body):
        return True
    return len(body) >= 16 and len(set(lowered)) <= 4


def _is_placeholder_key(value: str) -> bool:
    prefix = _PREFIX.match(value)
    return _is_placeholder_body(value[prefix.end() :] if prefix else value)


def _is_placeholder_password(value: str) -> bool:
    m = _PASSWORD.search(value)
    return m is not None and m.group(1).lower() in _PLACEHOLDER_PASSWORDS


class SecretDetector:
    type = DetectionType.SECRET

    def scan(self, text: str) -> list[Detection]:
        out: list[Detection] = []
        for pat in _KEY_PATTERNS:
            out.extend(
                Detection(self.type, m.start(), m.end(), KEY_CONFIDENCE)
                for m in pat.finditer(text)
                if not _is_placeholder_key(m.group())
            )
        pos = 0
        while True:
            b = _PEM_BEGIN.search(text, pos)
            if not b:
                break
            e = _PEM_END.search(text, b.end())
            end = e.end() if e else len(text)
            out.append(Detection(self.type, b.start(), end, KEY_CONFIDENCE))
            pos = end
        for m in _CONN.finditer(text):
            end = m.end()
            while end > m.start() and text[end - 1] in _TRAILING:
                end -= 1
            if not _is_placeholder_password(m.group()):
                out.append(Detection(self.type, m.start(), end, CONN_CONFIDENCE))
        # Keep an existing format-specific span when a field starts at the same value.
        known_starts = {d.start for d in out}
        out.extend(
            Detection(self.type, start, end, KEY_CONFIDENCE)
            for start, end in credential_spans(text)
            if start not in known_starts
        )
        return out
