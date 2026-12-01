"""AC-5: Thai phone numbers."""
import pytest

from veri.detectors.phone import PhoneDetector

det = PhoneDetector()


def found(text):
    return [text[d.start : d.end] for d in det.scan(text)]


@pytest.mark.parametrize(
    "value",
    [
        "0812345678",
        "081-234-5678",
        "081 234 5678",
        "08-1234-5678",
        "091.234.5678",
        "0612345678",
        "+66 81 234 5678",
        "+66812345678",
        "66812345678",
        "+66-81-234-5678",
        "02-123-4567",
        "021234567",
        "038-123-456",
        "053123456",
        "๐๘๑-๒๓๔-๕๖๗๘",
        "+66 2 123 4567",
    ],
)
def test_phone_forms(value):
    assert found(f"call {value} now") == [value]


@pytest.mark.parametrize(
    "text",
    [
        "0712345678",  # 07x is landline only with 9 digits total
        "0112345678",
        "08123456789",  # 11 digits
        "10812345678",
        "081234567890",
        "call 12345",
        "0812345",
    ],
)
def test_not_phone(text):
    assert found(text) == []


def test_embedded_in_longer_number():
    assert found("ref 99081234567811") == []
    assert found("x0812345678") == ["0812345678"]  # a letter is not a digit
    assert found("00812345678") == []


def test_glued_to_thai_text():
    assert found("โทร0812345678ครับ") == ["0812345678"]
