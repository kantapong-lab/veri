"""Read a bounded prefix from uploads that contain plain text."""
from __future__ import annotations

import re
from codecs import BOM_UTF16_BE, BOM_UTF16_LE, BOM_UTF32_BE, BOM_UTF32_LE
from io import TextIOWrapper
from typing import BinaryIO

_CHUNK_SIZE = 64 * 1024
_BINARY_CONTROLS = re.compile(r"[\x00-\x08\x0e-\x1a\x1c-\x1f\x7f]")
_DOCUMENT_HEADERS = (b"%PDF-", b"%!PS-Adobe", b"{\\rtf")


def read_text_prefix(file: BinaryIO, limit: int) -> tuple[str | None, str]:
    header = file.read(12)
    file.seek(0)
    if header.startswith(_DOCUMENT_HEADERS):
        return None, "unscanned"

    encoding = "utf-8-sig"
    if header.startswith((BOM_UTF32_LE, BOM_UTF32_BE)):
        encoding = "utf-32"
    elif header.startswith((BOM_UTF16_LE, BOM_UTF16_BE)):
        encoding = "utf-16"

    prefix = []
    remaining = limit + 1
    reader = TextIOWrapper(file, encoding=encoding, newline="")
    try:
        for chunk in iter(lambda: reader.read(_CHUNK_SIZE), ""):
            if _BINARY_CONTROLS.search(chunk):
                return None, "unscanned"
            if remaining:
                piece = chunk[:remaining]
                prefix.append(piece)
                remaining -= len(piece)
    except UnicodeError:
        return None, "unscanned"
    finally:
        reader.detach()
        file.seek(0)

    text = "".join(prefix)
    return text[:limit], "partial" if len(text) > limit else "scanned"
