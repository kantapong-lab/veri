"""AC-8: bank account needs a context keyword."""
import pytest

from veri.detectors.bank_account import BankAccountDetector

det = BankAccountDetector()


def found(text):
    return [text[d.start : d.end] for d in det.scan(text)]


@pytest.mark.parametrize(
    "text,value",
    [
        ("เลขที่บัญชี 1234567890", "1234567890"),
        ("โอนเข้าบัญชี 123-4-56789-0 ด้วย", "123-4-56789-0"),
        ("ธนาคารกสิกร 123456789012", "123456789012"),
        ("account no 1234567890", "1234567890"),
        ("ACCT: 1234567890", "1234567890"),
        ("pay to a/c 123 4 56789 0", "123 4 56789 0"),
        ("1234567890 เป็นเลขบัญชีของฉัน", "1234567890"),
        ("บัญชี๑๒๓๔๕๖๗๘๙๐", "๑๒๓๔๕๖๗๘๙๐"),
    ],
)
def test_with_keyword(text, value):
    assert found(text) == [value]


@pytest.mark.parametrize(
    "text",
    [
        "tracking number 1234567890",
        "1234567890",
        "Pls transfer to acount 1234567890",  # typo of keyword
        "เลขที่บัญช 1234567890",
        "account " + "x" * 50 + " 1234567890",  # keyword too far
        "account\n1234567890",  # different line
        "บัญชี 123456789",  # 9 digits
        "บัญชี 1234567890123",  # 13 digits
    ],
)
def test_without_keyword_or_wrong_length(text):
    assert found(text) == []


def test_span_is_number_only():
    text = "acct 1234567890"
    (d,) = det.scan(text)
    assert text[d.start : d.end] == "1234567890"
