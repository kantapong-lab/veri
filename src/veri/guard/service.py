"""guard(text, profile) -> GuardResult. Pure, no HTTP."""
from __future__ import annotations

from dataclasses import dataclass

from veri.detectors import scan
from veri.detectors.types import Detection, Detector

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


def guard(
    text: str, profile: Profile, *, person_names: Detector | None = None,
    internal_hosts: Detector | None = None,
) -> GuardResult:
    """Screen text under a profile.

    The top-level action is what strict_pdpa would do, also under monitor
    (ADR 0001); monitor leaves the text unchanged and marks every detection
    LOG_ONLY. A BLOCK result has empty sanitized text and no mask_map.
    """
    detections = scan(
        text, person_names=person_names, internal_hosts=internal_hosts,
        firewall_policies=profile is Profile.MONITOR,
    )
    strict = TABLES[Profile.STRICT_PDPA]
    top = most_severe([strict[d.type] for d in detections])
    table = TABLES[profile]
    items = [GuardDetection(d, table[d.type]) for d in detections]

    if profile is Profile.MONITOR or top is Action.ALLOW:
        return GuardResult(top, items, text, {})
    if top is Action.BLOCK:
        return GuardResult(top, items, "", {})
    sanitized, mask_map = mask(text, detections)
    return GuardResult(top, items, sanitized, mask_map)
