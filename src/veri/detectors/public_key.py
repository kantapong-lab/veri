"""Public key material (SSH public key lines, PUBLIC KEY blocks): never a finding."""
from __future__ import annotations

import re

_SSH_LINE = re.compile(
    r"(?:ssh-(?:rsa|ed25519|dss)|ecdsa-sha2-nistp[0-9]{3}|sk-ssh-ed25519@openssh\.com)"
    r" [A-Za-z0-9+/=]{20,4000}(?: [^\s]{1,100})?"
)
_PEM_BEGIN = re.compile(r"-----BEGIN [A-Z ]{0,30}PUBLIC KEY-----")
_PEM_END = re.compile(r"-----END [A-Z ]{0,30}PUBLIC KEY-----")


def public_key_spans(text: str) -> list[tuple[int, int]]:
    spans = [(m.start(), m.end()) for m in _SSH_LINE.finditer(text)]
    pos = 0
    while True:
        b = _PEM_BEGIN.search(text, pos)
        if not b:
            break
        e = _PEM_END.search(text, b.end())
        end = e.end() if e else len(text)
        spans.append((b.start(), end))
        pos = end
    return spans
