"""AC-4: Thai national ID."""
import pytest

from veri.detectors.thai_id import ThaiIdDetector, checksum_ok

VALID = "1100100012342"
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


@pytest.mark.parametrize(
    "value",
    [
        "1001 0000 1234 2",
        "1001.0000.1234.2",
        "1001 - 0000 - 1234 - 2",
        "1001  0000..1234--2",
        "๑๐๐๑.๐๐๐๐.๑๒๓๔.๒",
        "1.1001.00012.34.2",
    ],
)
def test_other_groupings_on_one_line_exact_span(value):
    text = f"id: {value}. ok"
    assert spans(text) == [(4, 4 + len(value))]


def test_both_passes_report_in_text_order():
    other, usual = "1001.0000.1234.2", VALID
    text = f"{other}, {usual}"
    assert spans(text) == [(0, len(other)), (len(other) + 2, len(text))]


def test_other_grouping_starting_with_zero_not_detected():
    assert checksum_ok("0001000012344")
    assert spans("id 0001 0000 1234 4") == []


@pytest.mark.parametrize(
    "text",
    [
        "id 7 1001 0000 1234 2",
        "id 1001 0000 1234 2 7",
        "id 1001.0000.1234.2. 5",
    ],
)
def test_no_window_inside_a_longer_chain(text):
    assert spans(text) == []


@pytest.mark.parametrize("joiner", ["\n", "\r\n", ",", "/", ":", "\t"])
def test_chain_not_joined_across_other_characters(joiner):
    assert spans(f"id 1001 0000{joiner}1234 2") == []


def test_other_grouping_with_invalid_checksum_not_detected():
    assert spans("id 1001 0000 1234 3") == []


def test_thai_digits_offsets_match_original():
    text = "เลข ๑๑๐๐๑๐๐๐๑๒๓๔๒ จบ"
    (d,) = det.scan(text)
    assert text[d.start : d.end] == "๑๑๐๐๑๐๐๐๑๒๓๔๒"
