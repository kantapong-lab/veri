"""SSH public key lines: an email inside a structurally valid one is not a finding.

The line is the algorithm name, the key and the comment. No other type is ever suppressed.
"""
from __future__ import annotations

import base64
import binascii
import re

from .types import Detection, DetectionType

_SSH_LINE = re.compile(
    r"(?P<alg>ssh-(?:rsa|ed25519|dss)|ecdsa-sha2-nistp[0-9]{3}|sk-ssh-ed25519@openssh\.com)"
    r" (?P<key>[A-Za-z0-9+/]{20,4000}={0,2})(?![A-Za-z0-9+/=])(?: [^\s]{1,100})?"
)


def _decode(encoded: str) -> bytes:
    """Strict base64; empty bytes when the text is not valid base64."""
    try:
        return base64.b64decode(encoded, validate=True)
    except (binascii.Error, ValueError):
        return b""


def _is_ssh_blob(blob: bytes, algorithm: str) -> bool:
    """Length-prefixed fields that consume the blob exactly, the first naming the algorithm."""
    fields: list[bytes] = []
    pos = 0
    while pos + 4 <= len(blob):
        size = int.from_bytes(blob[pos : pos + 4], "big")
        fields.append(blob[pos + 4 : pos + 4 + size])
        pos += 4 + size
    return pos == len(blob) and len(fields) > 1 and fields[0] == algorithm.encode()


def public_key_spans(text: str) -> list[tuple[int, int]]:
    """Spans of structurally valid SSH public key lines, comment included."""
    return [
        m.span()
        for m in _SSH_LINE.finditer(text)
        if _is_ssh_blob(_decode(m["key"]), m["alg"])
    ]


def _inside(d: Detection, spans: list[tuple[int, int]]) -> bool:
    return any(a <= d.start and d.end <= b for a, b in spans)


def drop_public_material(text: str, found: list[Detection]) -> list[Detection]:
    """Remove emails inside SSH public key lines."""
    spans = public_key_spans(text)
    return [d for d in found if not (d.type is DetectionType.EMAIL and _inside(d, spans))]
