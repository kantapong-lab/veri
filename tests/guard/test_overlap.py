"""V-9: every cluster of overlapping detections is reported and masked as one span."""
import pytest

from veri.detectors import Detection, DetectionType
from veri.detectors.registry import merge_overlaps
from veri.guard import Action, Profile, guard
from veri.guard.masking import restore

MOBILE_EMAIL = "089 765 4321@example.net"
LANDLINE_EMAIL = "02 765 4321@example.org"
INTL_PHONE_EMAIL = "+66 89 765 4321@example.net"
BANK_EMAIL = "246 802 4681@example.org"
BANK_PHONE = "0620 097531 2468"
TWO_BANK_GROUPINGS = "246 802 975310 8"
KEY_INTO_CARD = "sk-proj-Vd8Kq3Zm6Rt1Yw9Bn4Xc7-5555 5555 5555 4444"


@pytest.mark.parametrize(
    "prefix,value,kind",
    [
        ("ref: ", MOBILE_EMAIL, DetectionType.EMAIL),
        ("ref: ", LANDLINE_EMAIL, DetectionType.EMAIL),
        ("ref: ", INTL_PHONE_EMAIL, DetectionType.EMAIL),
        ("บัญชี ", BANK_EMAIL, DetectionType.EMAIL),
        ("โอน ", BANK_PHONE, DetectionType.BANK_ACCOUNT),
        ("บัญชี ", TWO_BANK_GROUPINGS, DetectionType.BANK_ACCOUNT),
    ],
    ids=["mobile_email", "landline_email", "intl_email", "bank_email", "bank_phone", "bank_bank"],
)
def test_overlap_is_masked_as_one_span_of_the_highest_priority_type(prefix, value, kind):
    text = f"{prefix}{value} ok"
    r = guard(text, Profile.STRICT_PDPA)
    placeholder = f"[{kind.value}_1]"
    assert r.sanitized_text == f"{prefix}{placeholder} ok"
    assert r.mask_map == {placeholder: value}
    assert restore(r.sanitized_text, r.mask_map) == text
    assert r.action is Action.MASK
    assert [(g.detection.type, g.action) for g in r.detections] == [(kind, Action.MASK)]


def test_secret_overlapping_a_card_blocks_as_one_secret_over_both():
    text = f"ref: {KEY_INTO_CARD} ok"
    r = guard(text, Profile.STRICT_PDPA)
    assert r.action is Action.BLOCK
    assert r.sanitized_text == ""
    assert r.mask_map == {}
    assert [
        (g.detection.type, g.detection.start, g.detection.end) for g in r.detections
    ] == [(DetectionType.SECRET, 5, 5 + len(KEY_INTO_CARD))]
    assert guard(text, Profile.MONITOR).action is Action.BLOCK


def found(kind, start, end, confidence=0.9):
    return Detection(kind, start, end, confidence)


@pytest.mark.parametrize(
    "winner,loser",
    [
        (DetectionType.SECRET, DetectionType.CREDIT_CARD),
        (DetectionType.SECRET, DetectionType.THAI_ID),
        (DetectionType.CREDIT_CARD, DetectionType.THAI_ID),
        (DetectionType.THAI_ID, DetectionType.EMAIL),
        (DetectionType.EMAIL, DetectionType.BANK_ACCOUNT),
        (DetectionType.BANK_ACCOUNT, DetectionType.PHONE),
    ],
)
def test_union_takes_the_higher_priority_type_and_its_confidence(winner, loser):
    detections = [found(loser, 0, 15, 0.99), found(winner, 10, 30, 0.8)]
    assert merge_overlaps(detections) == [found(winner, 0, 30, 0.8)]


def test_chain_and_containment_merge_into_one_span():
    detections = [
        found(DetectionType.EMAIL, 18, 30),
        found(DetectionType.BANK_ACCOUNT, 0, 20),
        found(DetectionType.PHONE, 2, 8),
        found(DetectionType.PHONE, 28, 40),
    ]
    assert merge_overlaps(detections) == [found(DetectionType.EMAIL, 0, 40)]


def test_touching_and_separate_detections_are_not_merged():
    detections = [
        found(DetectionType.SECRET, 0, 15),
        found(DetectionType.CREDIT_CARD, 15, 31),
        found(DetectionType.EMAIL, 40, 55),
    ]
    assert merge_overlaps(detections) == detections
