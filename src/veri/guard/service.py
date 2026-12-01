"""guard(text, profile) -> GuardResult. Pure, no HTTP."""
from __future__ import annotations

from dataclasses import dataclass

from veri.detectors import scan
from veri.detectors.types import Detection

from .masking import mask
from .profiles import TABLES, Action, Profile, most_severe


@dataclass(frozen=True)
class GuardDetection:
    detection: Detection
    action: Action


@dataclass(frozen=True)
class GuardResult:
    action: Action
    detections: list[GuardDetection]
    sanitized_text: str
    mask_map: dict[str, str]


def guard(text: str, profile: Profile) -> GuardResult:
    detections = scan(text)
    strict = TABLES[Profile.STRICT_PDPA]
    # Top-level action is what strict_pdpa would do, also under monitor (ADR 0001).
    top = most_severe([strict[d.type] for d in detections])
    table = TABLES[profile]
    items = [GuardDetection(d, table[d.type]) for d in detections]

    if profile is Profile.MONITOR or top is Action.ALLOW:
        return GuardResult(top, items, text, {})
    if top is Action.BLOCK:
        return GuardResult(top, items, "", {})
    sanitized, mask_map = mask(text, detections)
    return GuardResult(top, items, sanitized, mask_map)
