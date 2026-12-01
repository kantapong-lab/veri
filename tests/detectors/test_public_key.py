"""A PUBLIC KEY block or SSH key line may suppress EMAIL only."""
import base64

import pytest

from veri.detectors import scan

BEGIN = "-----BEGIN PUBLIC KEY-----"
END = "-----END PUBLIC KEY-----"
AWS_KEY = "AKIAABCDEFGH12345678"
CARD = "4111111111111111"
THAI_ID = "1100100012342"
PHONE = "0812345678"
ACCOUNT = "1234567890"


def b64(data):
    return base64.b64encode(data).decode()


def pem_wrapper(payload):
    """A closed PUBLIC KEY block whose outer DER header covers a base64 payload."""
    size = len(base64.b64decode("".join(payload.split()), validate=True))
    header = b64(bytes([0x30, size + 1, 0]))
    return f"{BEGIN}\n{header}\n{payload}\n{END}"


def ssh_wrapper(payload):
    """A structurally valid SSH key line whose base64 text ends with the payload."""
    fields = (b"ssh-ed25519", b"\x00\x3f" + base64.b64decode(payload, validate=True))
    blob = b"".join(len(f).to_bytes(4, "big") + f for f in fields)
    return f"ssh-ed25519 {b64(blob)}"


def found(text):
    return [(d.type.value, text[d.start : d.end]) for d in scan(text)]


@pytest.mark.parametrize(
    "text,expected",
    [
        (f"{BEGIN}\nMBAA\n{AWS_KEY}\n{END}", ("SECRET", AWS_KEY)),
        (f"{BEGIN}\nMA0A\n{CARD}\n{END}", ("CREDIT_CARD", CARD)),
    ],
)
def test_review_crafted_pem_wrappers_do_not_hide_the_value(text, expected):
    assert found(text) == [expected]


@pytest.mark.parametrize(
    "payload,expected",
    [
        (f"{THAI_ID}AAA", ("THAI_ID", THAI_ID)),
        (f"{PHONE}AA", ("PHONE", PHONE)),
        (f"account\n{ACCOUNT}AAA", ("BANK_ACCOUNT", ACCOUNT)),
    ],
)
def test_pem_public_key_block_does_not_hide_non_email_values(payload, expected):
    assert found(pem_wrapper(payload)) == [expected]


@pytest.mark.parametrize(
    "prefix,payload,expected",
    [
        ("", AWS_KEY, ("SECRET", AWS_KEY)),
        ("", CARD, ("CREDIT_CARD", CARD)),
        ("", f"{THAI_ID}AAA", ("THAI_ID", THAI_ID)),
        ("", f"{PHONE}AA", ("PHONE", PHONE)),
        ("account ", f"{ACCOUNT}AA", ("BANK_ACCOUNT", ACCOUNT)),
    ],
)
def test_ssh_key_does_not_hide_non_email_values(prefix, payload, expected):
    assert found(prefix + ssh_wrapper(payload)) == [expected]


def test_email_like_ssh_algorithm_name_and_comment_stay_excluded():
    algorithm = b"sk-ssh-ed25519@openssh.com"
    blob = b"".join(len(f).to_bytes(4, "big") + f for f in (algorithm, bytes(range(32))))
    line = f"{algorithm.decode()} {b64(blob)} dev@laptop.example.com"
    assert found(line) == []
