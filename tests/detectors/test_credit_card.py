"""AC-7: credit card, Luhn."""
import pytest

from veri.detectors.credit_card import CreditCardDetector
from veri.detectors.normalize import luhn_ok, normalize
from veri.detectors.registry import scan

det = CreditCardDetector()


def found(text):
    return [text[d.start : d.end] for d in det.scan(text)]


def digits_of(number):
    return "".join(c for c in normalize(number) if c.isdigit())


@pytest.mark.parametrize(
    "value",
    [
        "4111111111111111",
        "4111 1111 1111 1111",
        "4111-1111-1111-1111",
        "378282246310005",
        "3782 822463 10005",
        "6011111111111117",
        "4222222222222",
        "๔๑๑๑๑๑๑๑๑๑๑๑๑๑๑๑",
    ],
)
def test_valid_cards(value):
    assert found(f"card {value} ok") == [value]


def test_luhn_failure_not_detected():
    assert found("card 4111111111111112") == []
    assert found("card 4111 1111 1111 1112") == []


def test_trailing_expiry_digits_do_not_hide_the_card():
    text = "4111 1111 1111 1111 12/26"
    assert found(text) == ["4111 1111 1111 1111"]


def test_card_after_another_number():
    assert found("1100100012342 4111111111111111") == ["4111111111111111"]
    assert found("ref 12 4111 1111 1111 1111") == ["4111 1111 1111 1111"]


def test_expiry_month_cannot_extend_a_valid_card():
    assert found("card 4111 1111 1111 1111 3/28") == ["4111 1111 1111 1111"]


def test_expiry_month_cannot_make_an_invalid_card_pass_luhn():
    assert found("card 4111111111111112 09/2028") == []


def test_too_short_or_long():
    assert found("411111111111") == []
    assert found("4" * 25) == []


@pytest.mark.parametrize(
    "number,phone",
    [
        ("087-305-9142 000", "087-305-9142"),
        ("093 618 2475 009", "093 618 2475"),
        ("๐๘๗-๓๐๕-๙๑๔๒ ๐๐๐", "๐๘๗-๓๐๕-๙๑๔๒"),
        ("๐๙๓ ๖๑๘ ๒๔๗๕ ๐๐๙", "๐๙๓ ๖๑๘ ๒๔๗๕"),
    ],
)
def test_phone_followed_by_digits_is_a_phone_not_a_card(number, phone):
    assert luhn_ok(digits_of(number))
    assert [(d.type.value, d.start, d.end) for d in scan(f"โทร {number}")] == [
        ("PHONE", 4, 4 + len(phone))
    ]


@pytest.mark.parametrize(
    "number",
    [
        "0642739158029",
        "๐๖๔๒๗๓๙๑๕๘๐๒๙",
        "07361592840002",
        "073615928404000",
        "0736159284041006",
        "07361592840417004",
        "073615928404173003",
        "0736159284041730001",
        "0736 1592 8404 1006",
        "0736-1592-8404-1006",
        "๐๗๓๖๑๕๙๒๘๔๐๔๑๐๐๖",
    ],
)
def test_number_starting_with_zero_is_never_a_card(number):
    assert luhn_ok(digits_of(number))
    assert found(f"เลข {number}") == []


def test_card_written_after_a_number_starting_with_zero_is_still_found():
    assert found("ref 001 4111 1111 1111 1111") == ["4111 1111 1111 1111"]


def test_valid_thai_id_is_not_a_card():
    from veri.detectors.thai_id import checksum_ok

    for n in range(1_000_000_000_000, 1_000_000_001_000):
        s = str(n)
        if luhn_ok(s) and checksum_ok(s):
            assert found(s) == []
            return
    raise AssertionError("no sample found")
