"""Public key material (SSH public key lines, PUBLIC KEY blocks): never a finding.

Only a structurally valid key is excluded. The comment of a valid SSH line excludes emails only.
"""
from __future__ import annotations

import base64
import binascii
import re

from .types import Detection, DetectionType

_SSH_LINE = re.compile(
    r"(?P<alg>ssh-(?:rsa|ed25519|dss)|ecdsa-sha2-nistp[0-9]{3}|sk-ssh-ed25519@openssh\.com)"
    r" (?P<key>[A-Za-z0-9+/]{20,4000}={0,2})(?![A-Za-z0-9+/=])(?P<comment> [^\s]{1,100})?"
)
_PEM_BLOCK = re.compile(
    r"-----BEGIN (?P<label>[A-Z ]{0,30}PUBLIC KEY)-----"
    r"(?P<body>[A-Za-z0-9+/=\s]{1,8000}?)"
    r"-----END (?P=label)-----"
)
_DER_SEQUENCE = 0x30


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


def _is_der_sequence(der: bytes) -> bool:
    """One DER SEQUENCE whose declared length covers the whole input."""
    if len(der) < 2 or der[0] != _DER_SEQUENCE:
        return False
    if der[1] < 0x80:
        return len(der) == 2 + der[1]
    width = der[1] & 0x7F
    if width not in (1, 2) or len(der) < 2 + width:
        return False
    return len(der) == 2 + width + int.from_bytes(der[2 : 2 + width], "big")


def public_key_spans(text: str) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """(key material spans, SSH comment spans) of structurally valid public keys."""
    keys: list[tuple[int, int]] = []
    comments: list[tuple[int, int]] = []
    for m in _SSH_LINE.finditer(text):
        if _is_ssh_blob(_decode(m["key"]), m["alg"]):
            keys.append((m.start(), m.end("key")))
            if m["comment"]:
                comments.append(m.span("comment"))
    for m in _PEM_BLOCK.finditer(text):
        lines = [line.strip() for line in m["body"].splitlines()]
        if _is_der_sequence(_decode("".join(lines))):
            keys.append(m.span())
    return keys, comments


def _inside(d: Detection, spans: list[tuple[int, int]]) -> bool:
    return any(a <= d.start and d.end <= b for a, b in spans)


def drop_public_material(text: str, found: list[Detection]) -> list[Detection]:
    """Remove detections inside key material, and emails inside SSH key comments."""
    keys, comments = public_key_spans(text)
    return [
        d
        for d in found
        if not _inside(d, keys) and not (d.type is DetectionType.EMAIL and _inside(d, comments))
    ]
