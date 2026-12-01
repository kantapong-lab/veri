"""Secrets: known-prefix API keys, private key blocks, connection strings."""
from __future__ import annotations

import re

from .types import Detection, DetectionType

_B = r"(?<![A-Za-z0-9_-])"
_KEY_PATTERNS = [
    re.compile(_B + r"(?:AKIA|ASIA)[A-Z0-9]{16}(?![A-Za-z0-9])"),  # AWS access key id
    re.compile(_B + r"sk-(?:proj-)?[A-Za-z0-9_-]{20,200}(?![A-Za-z0-9_-])"),  # OpenAI
    re.compile(_B + r"(?:sk_live|sk_test|rk_live)_[A-Za-z0-9]{16,99}(?![A-Za-z0-9_])"),  # Stripe
    re.compile(_B + r"gh[pousr]_[A-Za-z0-9]{36,255}(?![A-Za-z0-9_])"),  # GitHub
    re.compile(_B + r"github_pat_[A-Za-z0-9_]{22,255}(?![A-Za-z0-9_])"),  # GitHub fine-grained
]
_PEM_BEGIN = re.compile(r"-----BEGIN [A-Z ]{0,30}PRIVATE KEY-----")
_PEM_END = re.compile(r"-----END [A-Z ]{0,30}PRIVATE KEY-----")
_CONN = re.compile(
    r"(?<![A-Za-z0-9+.-])(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://"
    r"[A-Za-z0-9._~%-]{0,64}:[A-Za-z0-9._~%!$&*+,;=-]{1,128}@"
    r"[A-Za-z0-9._~:/?#\[\]!$&()*+,;=%-]{1,255}"
)
_TRAILING = ".,;:!?)"
KEY_CONFIDENCE = 1.0
CONN_CONFIDENCE = 0.9


class SecretDetector:
    type = DetectionType.SECRET

    def scan(self, text: str) -> list[Detection]:
        out: list[Detection] = []
        for pat in _KEY_PATTERNS:
            out.extend(
                Detection(self.type, m.start(), m.end(), KEY_CONFIDENCE)
                for m in pat.finditer(text)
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
                end -= 1  # sentence punctuation is not part of the URL
            out.append(Detection(self.type, m.start(), end, CONN_CONFIDENCE))
        return out
