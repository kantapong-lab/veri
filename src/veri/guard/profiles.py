"""Profiles: detection type to action tables."""
from __future__ import annotations

from enum import Enum

from veri.detectors.types import DetectionType


class Action(str, Enum):
    ALLOW = "ALLOW"
    LOG_ONLY = "LOG_ONLY"
    MASK = "MASK"
    BLOCK = "BLOCK"


class Profile(str, Enum):
    MONITOR = "monitor"
    STRICT_PDPA = "strict_pdpa"


DEFAULT_PROFILE = Profile.STRICT_PDPA

STRICT_PDPA_ACTIONS: dict[DetectionType, Action] = {
    DetectionType.THAI_ID: Action.MASK,
    DetectionType.PHONE: Action.MASK,
    DetectionType.EMAIL: Action.MASK,
    DetectionType.PERSON_NAME: Action.MASK,
    DetectionType.BANK_ACCOUNT: Action.MASK,
    DetectionType.CREDIT_CARD: Action.BLOCK,
    DetectionType.SECRET: Action.BLOCK,
    DetectionType.INTERNAL_HOST: Action.MASK,
    DetectionType.PRIVATE_IP: Action.MASK,
    DetectionType.FIREWALL_POLICY: Action.ALLOW,
    DetectionType.SECURITY_FINDING: Action.ALLOW,
}

MONITOR_ACTIONS: dict[DetectionType, Action] = {t: Action.LOG_ONLY for t in DetectionType}

TABLES = {
    Profile.STRICT_PDPA: STRICT_PDPA_ACTIONS,
    Profile.MONITOR: MONITOR_ACTIONS,
}

_SEVERITY = {Action.ALLOW: 0, Action.LOG_ONLY: 1, Action.MASK: 2, Action.BLOCK: 3}


def most_severe(actions: list[Action]) -> Action:
    if not actions:
        return Action.ALLOW
    return max(actions, key=lambda a: _SEVERITY[a])
