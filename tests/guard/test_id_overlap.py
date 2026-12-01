"""V-7 and V-8: a THAI_ID and everything overlapping it are reported as one span."""
import pytest

from veri.detectors import Detection, DetectionType
from veri.detectors.registry import merge_id_overlaps
from veri.detectors.thai_id import checksum_ok
from veri.guard import Action, Profile, guard
from veri.guard.masking import restore

REPORTED_PHONE = "(081) 234 5678 000008"
REPORTED_EMAIL = "1001 000 000000@example.com"
INTL_PHONE_THEN_ID = "+66 81 234 5678 00"
PHONE_THEN_ID = "(089) 765 4321 000001"
ID_THEN_EMAIL = "3071 000 000006@example.net"
ID_INSIDE_EMAIL = "1582.000.000006@example.com"
PHONE_ID_EMAIL = "(089) 765 4321 000001@example.org"
KEY_THEN_ID = "sk-proj-Qm7Rv2Kd9Tb4Wn6Xc3Lpz" + "7315 000 000000"
CARD_EMAIL_ID = "3071 000 000006_4012888888881881@example.net"
PRINTED_ID_PLAIN_EMAIL = "1001000012342@example.com"
PRINTED_ID_DASHED_EMAIL = "1-0010-00012-34-2@example.com"
KEY_INTO_PRINTED_ID = "sk-proj-Hs4Jn8Bw1Ye6Ua3Fq7Mkd" + "1 0010 00012 34 2"
CARD_EMAIL_PRINTED_ID = "1-0010-00012-34-2_5555555555554444@example.net"


@pytest.mark.parametrize(
    "digits",
    [
        "2345678000008",
        "1001000000000",
        "6681234567800",
        "7654321000001",
        "3071000000006",
        "1582000000006",
        "7315000000000",
        "1001000012342",
    ],
)
def test_synthetic_values_pass_the_checksum(digits):
    assert checksum_ok(digits)


@pytest.mark.parametrize(
    "value",
    [
        REPORTED_PHONE,
        REPORTED_EMAIL,
        INTL_PHONE_THEN_ID,
        PHONE_THEN_ID,
        ID_THEN_EMAIL,
        ID_INSIDE_EMAIL,
        PHONE_ID_EMAIL,
        PRINTED_ID_PLAIN_EMAIL,
        PRINTED_ID_DASHED_EMAIL,
    ],
)
def test_overlap_is_masked_as_one_thai_id(value):
    text = f"ref: {value} ok"
    r = guard(text, Profile.STRICT_PDPA)
    assert r.sanitized_text == "ref: [THAI_ID_1] ok"
    assert r.mask_map == {"[THAI_ID_1]": value}
    assert restore(r.sanitized_text, r.mask_map) == text
    assert r.action is Action.MASK
    assert [(g.detection.type, g.action) for g in r.detections] == [
        (DetectionType.THAI_ID, Action.MASK)
    ]


@pytest.mark.parametrize(
    "value,kind",
    [
        (KEY_THEN_ID, DetectionType.SECRET),
        (CARD_EMAIL_ID, DetectionType.CREDIT_CARD),
        (KEY_INTO_PRINTED_ID, DetectionType.SECRET),
        (CARD_EMAIL_PRINTED_ID, DetectionType.CREDIT_CARD),
    ],
)
def test_overlap_with_a_blocking_type_keeps_that_type_and_blocks(value, kind):
    text = f"ref: {value} ok"
    r = guard(text, Profile.STRICT_PDPA)
    assert r.action is Action.BLOCK
    assert r.sanitized_text == ""
    assert r.mask_map == {}
    assert [
        (g.detection.type, g.detection.start, g.detection.end) for g in r.detections
    ] == [(kind, 5, 5 + len(value))]
    assert guard(text, Profile.MONITOR).action is Action.BLOCK


def found(kind, start, end, confidence=0.9):
    return Detection(kind, start, end, confidence)


@pytest.mark.parametrize(
    "blocking", [DetectionType.CREDIT_CARD, DetectionType.SECRET]
)
def test_direct_overlap_with_a_blocking_type_takes_its_type_and_confidence(blocking):
    detections = [
        found(DetectionType.THAI_ID, 0, 15, 0.99),
        found(blocking, 10, 30, 0.9),
    ]
    assert merge_id_overlaps(detections) == [found(blocking, 0, 30, 0.9)]


def test_chain_of_overlaps_merges_into_one_span():
    detections = [
        found(DetectionType.EMAIL, 18, 30),
        found(DetectionType.THAI_ID, 0, 15, 0.99),
        found(DetectionType.BANK_ACCOUNT, 12, 20),
        found(DetectionType.PHONE, 28, 40),
    ]
    assert merge_id_overlaps(detections) == [found(DetectionType.THAI_ID, 0, 40, 0.99)]


def test_touching_and_unrelated_detections_are_left_alone():
    detections = [
        found(DetectionType.THAI_ID, 0, 15, 0.99),
        found(DetectionType.PHONE, 15, 25),
        found(DetectionType.EMAIL, 30, 45),
        found(DetectionType.PHONE, 40, 50),
    ]
    assert merge_id_overlaps(detections) == detections
