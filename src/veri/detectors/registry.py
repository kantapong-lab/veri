"""Run every detector, union overlaps around regrouped Thai IDs, then resolve by priority."""
from __future__ import annotations

from .bank_account import BankAccountDetector
from .credit_card import CreditCardDetector
from .email import EmailDetector
from .phone import PhoneDetector
from .public_key import drop_public_material
from .secrets import SecretDetector
from .thai_id import ThaiIdDetector, regrouped_spans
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


def _clusters(detections: list[Detection]) -> list[list[Detection]]:
    """Group detections that share code points, directly or through other detections."""
    clusters: list[list[Detection]] = []
    reach = 0
    for d in sorted(detections, key=lambda d: d.start):
        if d.start >= reach:
            clusters.append([])
        clusters[-1].append(d)
        reach = max(reach, d.end)
    return clusters


def _union(cluster: list[Detection]) -> Detection:
    """One detection over a whole cluster, typed as its highest priority member."""
    top = min(cluster, key=lambda d: (PRIORITY[d.type], -d.confidence))
    end = max(d.end for d in cluster)
    return Detection(top.type, cluster[0].start, end, top.confidence)


def merge_regrouped_ids(
    detections: list[Detection], regrouped: set[tuple[int, int]]
) -> list[Detection]:
    """Union each cluster holding a THAI_ID at a regrouped span; keep the rest as they are."""
    out: list[Detection] = []
    for cluster in _clusters(detections):
        if any(
            d.type is DetectionType.THAI_ID and (d.start, d.end) in regrouped
            for d in cluster
        ):
            out.append(_union(cluster))
        else:
            out.extend(cluster)
    return out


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
    visible = drop_public_material(text, found)
    return resolve(merge_regrouped_ids(visible, regrouped_spans(text)))
