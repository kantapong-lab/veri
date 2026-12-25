"""Run every detector, then union each overlapping cluster, typed by priority."""
from __future__ import annotations

from .bank_account import BankAccountDetector
from .credit_card import CreditCardDetector
from .email import EmailDetector
from .firewall_policy import FirewallPolicyDetector
from .phone import PhoneDetector
from .private_ip import PrivateIPDetector
from .public_key import drop_public_material
from .secrets import SecretDetector
from .security_finding import SecurityFindingDetector
from .thai_id import ThaiIdDetector
from .types import Detection, DetectionType, Detector

DETECTORS: tuple[Detector, ...] = (
    SecretDetector(),
    CreditCardDetector(),
    ThaiIdDetector(),
    EmailDetector(),
    BankAccountDetector(),
    PhoneDetector(),
    PrivateIPDetector(),
)

PRIORITY = {
    DetectionType.SECRET: 0,
    DetectionType.CREDIT_CARD: 1,
    DetectionType.INTERNAL_HOST: 2,
    DetectionType.PRIVATE_IP: 3,
    DetectionType.THAI_ID: 4,
    DetectionType.EMAIL: 5,
    DetectionType.BANK_ACCOUNT: 6,
    DetectionType.PHONE: 7,
    DetectionType.PERSON_NAME: 8,
    DetectionType.FIREWALL_POLICY: 9,
    DetectionType.SECURITY_FINDING: 10,
}
_FIREWALL_POLICIES = FirewallPolicyDetector()
_SECURITY_FINDINGS = SecurityFindingDetector()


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


def merge_overlaps(detections: list[Detection]) -> list[Detection]:
    """Union every overlapping cluster; the result is sorted and non-overlapping."""
    return [_union(cluster) for cluster in _clusters(detections)]


def scan(
    text: str, *, person_names: Detector | None = None, internal_hosts: Detector | None = None,
    monitor_findings: bool = False,
) -> list[Detection]:
    found: list[Detection] = []
    for det in DETECTORS:
        found.extend(det.scan(text))
    for det in (person_names, internal_hosts):
        if det is not None:
            found.extend(det.scan(text))
    if monitor_findings:
        found.extend(_FIREWALL_POLICIES.scan(text))
        found.extend(_SECURITY_FINDINGS.scan(text, found))
    return merge_overlaps(drop_public_material(text, found))
