"""AC-8: bank account needs account context; misspellings, bank names and transfer verbs count."""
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
    "text,value",
    [
        ("Pls transfer to acount 1234567890", "1234567890"),
        ("my accnt 1234567890", "1234567890"),
        ("เลขที่บัญช 1234567890", "1234567890"),
        ("บ/ช 1234567890", "1234567890"),
        ("โอนเงินกสิกร 123-4-56789-0", "123-4-56789-0"),
        ("SCB 1234567890", "1234567890"),
        ("ไทยพาณิชย์ 1234-5678-9012", "1234-5678-9012"),
        ("ttb 123-123-1234", "123-123-1234"),
        ("โอนเงิน 1234567890 ให้หน่อย", "1234567890"),
        ("ยอดเข้า 1234567890", "1234567890"),
        ("พร้อมเพย์ที่ 1234567890", "1234567890"),
        ("1234567890 KBANK", "1234567890"),
        ("บัญชี:\n1234567890", "1234567890"),
        ("โอนเข้า" + "x" * 50 + " 1234567890", "1234567890"),
    ],
)
def test_misspellings_bank_names_and_transfer_verbs(text, value):
    assert found(text) == [value]


@pytest.mark.parametrize(
    "text",
    [
        "tracking number 1234567890",
        "1234567890",
        "พัสดุเลขที่ 1234567890 กำลังส่ง",
        "order no 1234567890 confirmed",
        "ใบเสร็จเลขที่ 123456789012",
        "invoice 1234567890 due soon",
        "ticket 1234567890",
        "HN 1234567890",
        "โอนแล้ว order 1234567890",
        "บัญชี 123456789",
        "บัญชี 1234567890123",
        "account " + "x" * 90 + " 1234567890",
        "บัญชีเก่า\n\n1234567890",
        "โทร 0812345678 บัญชีอยู่ข้างล่าง",
        "พร้อมเพย์ 0812345678",
        "ใช้ได้ที่ scbx-store 1234567890",
    ],
)
def test_negative_context_or_wrong_length(text):
    assert found(text) == []


def test_span_is_number_only():
    text = "acct 1234567890"
    (d,) = det.scan(text)
    assert text[d.start : d.end] == "1234567890"


def test_dash_groupings_must_use_one_separator():
    assert found("account 123-4 56789-0") == []
    assert found("account 4444-3333-2222") == ["4444-3333-2222"]
