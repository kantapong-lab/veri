"""Run every detector and resolve overlaps with one rule."""
from __future__ import annotations

from .bank_account import BankAccountDetector
from .credit_card import CreditCardDetector
from .email import EmailDetector
from .phone import PhoneDetector
from .public_key import public_key_spans
from .secrets import SecretDetector
from .thai_id import ThaiIdDetector
from .types import Detection, DetectionType, Detector

DETECTORS: tuple[Detector, ...] = (
    SecretDetector(),
    CreditCardDetector(),
    ThaiIdDetector(),
    EmailDetector(),
    BankAccountDetector(),
    PhoneDetector(),
)

PRIORITY = {
    DetectionType.SECRET: 0,
    DetectionType.CREDIT_CARD: 1,
    DetectionType.THAI_ID: 2,
    DetectionType.EMAIL: 3,
    DetectionType.BANK_ACCOUNT: 4,
    DetectionType.PHONE: 5,
}


def resolve(detections: list[Detection]) -> list[Detection]:
    """Keep by priority; within a type longer then earlier; drop overlaps."""
    ordered = sorted(
        detections, key=lambda d: (PRIORITY[d.type], -(d.end - d.start), d.start)
    )
    kept: list[Detection] = []
    for d in ordered:
        if all(d.end <= k.start or d.start >= k.end for k in kept):
            kept.append(d)
    return sorted(kept, key=lambda d: d.start)


def scan(text: str) -> list[Detection]:
    found: list[Detection] = []
    for det in DETECTORS:
        found.extend(det.scan(text))
    keys = public_key_spans(text)
    if keys:
        found = [d for d in found if not any(a <= d.start and d.end <= b for a, b in keys)]
    return resolve(found)
