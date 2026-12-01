"""AC-4: Thai national ID."""
import pytest

from veri.detectors.thai_id import ThaiIdDetector, checksum_ok

VALID = "1100100012342"  # synthetic, province digits 00, valid checksum
BAD = "1100100012343"
det = ThaiIdDetector()


def spans(text):
    return [(d.start, d.end) for d in det.scan(text)]


def test_checksum():
    assert checksum_ok(VALID)
    assert not checksum_ok(BAD)


@pytest.mark.parametrize(
    "value",
    [
        VALID,
        "1-1001-00012-34-2",
        "1 1001 00012 34 2",
        "๑๑๐๐๑๐๐๐๑๒๓๔๒",
        "๑-๑๐๐๑-๐๐๐๑๒-๓๔-๒",
    ],
)
def test_valid_forms_exact_span(value):
    text = f"id: {value} ok"
    assert spans(text) == [(4, 4 + len(value))]


def test_invalid_checksum_not_detected():
    assert spans(f"id {BAD}") == []
    assert spans("id 1-1001-00012-34-3") == []


def test_not_embedded_in_longer_digits():
    assert spans(f"9{VALID}") == []
    assert spans(f"{VALID}9") == []


def test_thai_digits_offsets_match_original():
    text = "เลข ๑๑๐๐๑๐๐๐๑๒๓๔๒ จบ"
    (d,) = det.scan(text)
    assert text[d.start : d.end] == "๑๑๐๐๑๐๐๐๑๒๓๔๒"
