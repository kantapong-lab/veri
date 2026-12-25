"""Shared detector types. No field ever holds a matched value."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class DetectionType(str, Enum):
    THAI_ID = "THAI_ID"
    PHONE = "PHONE"
    EMAIL = "EMAIL"
    CREDIT_CARD = "CREDIT_CARD"
    BANK_ACCOUNT = "BANK_ACCOUNT"
    SECRET = "SECRET"
    PERSON_NAME = "PERSON_NAME"
    INTERNAL_HOST = "INTERNAL_HOST"
    PRIVATE_IP = "PRIVATE_IP"
    FIREWALL_POLICY = "FIREWALL_POLICY"
    SECURITY_FINDING = "SECURITY_FINDING"


@dataclass(frozen=True)
class Detection:
    """Span into the ORIGINAL text, code points, end exclusive."""

    type: DetectionType
    start: int
    end: int
    confidence: float


class Detector(Protocol):
    type: DetectionType

    def scan(self, text: str) -> list[Detection]: ...
