"""Reversible masking with [TYPE_n] placeholders."""
from __future__ import annotations

from veri.detectors.types import Detection


def mask(text: str, detections: list[Detection]) -> tuple[str, dict[str, str]]:
    """Replace each (non-overlapping, sorted) detection with its own placeholder.

    An index is skipped if the placeholder text already occurs in the input, so
    restoring by plain replacement is exact.
    """
    counters: dict[str, int] = {}
    mask_map: dict[str, str] = {}
    parts: list[str] = []
    cursor = 0
    for d in detections:
        name = d.type.value
        n = counters.get(name, 0) + 1
        while f"[{name}_{n}]" in text:
            n += 1
        counters[name] = n
        placeholder = f"[{name}_{n}]"
        mask_map[placeholder] = text[d.start : d.end]
        parts.append(text[cursor : d.start])
        parts.append(placeholder)
        cursor = d.end
    parts.append(text[cursor:])
    return "".join(parts), mask_map


def restore(sanitized: str, mask_map: dict[str, str]) -> str:
    out = sanitized
    for placeholder, original in mask_map.items():
        out = out.replace(placeholder, original)
    return out
