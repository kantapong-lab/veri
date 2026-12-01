"""Category-level rules from docs/annotation-guideline.md, written as fresh synthetic cases."""
import pytest

from veri.detectors import scan
from veri.detectors.credit_card import CreditCardDetector
from veri.detectors.email import EmailDetector
from veri.detectors.normalize import luhn_ok
from veri.detectors.phone import PhoneDetector
from veri.detectors.secrets import SecretDetector
from veri.detectors.thai_id import checksum_ok

email, phone, secret, card = EmailDetector(), PhoneDetector(), SecretDetector(), CreditCardDetector()
BODY = "aB3dE5gH7jK9mN1pQ3sT5vW7yZ"


def values(detector, text):
    return [text[d.start : d.end] for d in detector.scan(text)]


@pytest.mark.parametrize(
    "text",
    [
        "git clone git@github.com:acme/widgets.git",
        "remote origin deploy@git.example.org:team/app",
        "scp backup@host.example.com:/var/data .",
        "ssh://git@github.com/acme/widgets.git",
        "https://user:hunter2@example.com/path",
        "follow @acme_support today",
    ],
)
def test_email_negatives(text):
    assert values(email, text) == []


def test_email_still_found_beside_a_colon():
    assert values(email, "write to ops@example.com: thanks") == ["ops@example.com"]
    assert values(email, "contact: ops@example.com") == ["ops@example.com"]


@pytest.mark.parametrize(
    "key",
    [
        "sk-test-" + "x" * 30,
        "sk-" + "x" * 40,
        "sk-YOUR_API_KEY_HERE_" + "a" * 10,
        "sk-proj-example" + BODY,
        "AKIA" + "IOSFODNN7EXAMPLE",
        "ghp_" + "0" * 36,
        "ghp_dummy" + BODY + "abcd",
        "sk_live_changeme" + "A" * 12,
        "AKIA" + "A" * 16,
    ],
)
def test_placeholder_keys_are_not_secrets(key):
    assert values(secret, f"token {key} end") == []


@pytest.mark.parametrize("casing", [str.lower, str.upper, str.title])
@pytest.mark.parametrize("word", ["password", "passwd", "changeme", "example", "dummy"])
def test_exact_placeholder_connection_passwords_are_not_secrets(word, casing):
    assert values(secret, f"postgres://app:{casing(word)}@localhost/db") == []


@pytest.mark.parametrize(
    "text",
    [
        "postgres://u:Zk9yourQ7@db/x",
        "postgres://u:aaaaaa9!K@db/x",
        "postgres://app:YOUR_PASSWORD@localhost/db",
        "redis://:xxxxxxxx@cache.internal:6379",
        "mysql://root:example1@db.internal/app",
        "mysql://root:mydummy@db.internal/app",
        "mysql://root:changeme!@db.internal/app",
        "mysql://root:placeholder@db.internal/app",
    ],
)
def test_connection_passwords_that_only_resemble_placeholders_are_secrets(text):
    assert values(secret, text) == [text]


def test_real_format_secrets_stay_positive():
    key = "sk-proj-" + BODY + BODY
    assert values(secret, f"k {key}") == [key]
    conn = "postgres://app:Zk39sLq72pW@db.internal:5432/prod"
    assert values(secret, conn) == [conn]
    pem = "-----BEGIN PRIVATE KEY-----\nQUJDREVGRw==\n-----END PRIVATE KEY-----"
    assert values(secret, pem) == [pem]


def test_public_keys_produce_no_findings():
    ssh = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl dev@laptop.example.com"
    pem = "-----BEGIN PUBLIC KEY-----\nMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAE0123456789012\n-----END PUBLIC KEY-----"
    assert scan(f"authorized key: {ssh}") == []
    assert scan(f"cert:\n{pem}\nend") == []


@pytest.mark.parametrize(
    "value",
    [
        "+66 (0) 81 234 5678",
        "(+66) 81-234-5678",
        "+66 081 234 5678",
        "081.234.5678",
        "(081) 234-5678",
        "(02) 123-4567",
        "0-2123-4567",
        "02.123.4567",
        "(053) 123-456",
        "๐๘๑ ๒๓๔ ๕๖๗๘",
        "66 81 234 5678",
        "+66-2-123-4567",
    ],
)
def test_phone_forms(value):
    assert values(phone, f"โทร {value} ครับ") == [value]


@pytest.mark.parametrize(
    "text,value",
    [
        ("02-123-4567 ต่อ 105", "02-123-4567"),
        ("02-123-4567 ext. 12", "02-123-4567"),
        ("02-123-4567#123", "02-123-4567"),
        ("tel.0812345678ครับ", "0812345678"),
    ],
)
def test_phone_extension_is_not_part_of_the_span(text, value):
    assert values(phone, text) == [value]


@pytest.mark.parametrize(
    "text",
    ["ราคา 1,234,567.89 บาท", "วันที่ 2024-12-01", "เวอร์ชัน 3.11.4", "เวลา 08.30-09.30 น.", "order 20241201123", "08-12-2567"],
)
def test_phone_negatives(text):
    assert values(phone, text) == []


def test_thirteen_digit_non_id_failing_luhn_is_not_flagged_by_any_detector():
    for number in ("1234567890123", "8850000123456", "4-1234-56789-01-2"):
        assert not checksum_ok(number.replace("-", ""))
        assert scan(f"เลขบัตร ปชช. {number}") == []


@pytest.mark.parametrize(
    "value",
    [
        "2000000000008",
        "5000000000005",
        "8850000000000",
        "8850 000 000 000",
        "5000-000-000-005",
        "๘๘๕๐๐๐๐๐๐๐๐๐๐",
    ],
)
def test_thirteen_digit_non_id_passing_luhn_is_a_card_for_a_nonzero_first_digit(value):
    assert [(d.type.value, d.start) for d in scan(f"เลข {value}")] == [("CREDIT_CARD", 4)]


def test_thirteen_digit_non_id_in_id_grouping_is_not_a_card():
    assert luhn_ok("8850000000000")
    assert values(card, "8-8500-00000-00-0") == []
