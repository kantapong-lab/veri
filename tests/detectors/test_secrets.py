"""AC-9: secrets. All keys here are made-up strings built at runtime."""
import pytest

from veri.detectors.secrets import SecretDetector

det = SecretDetector()
A = "aB3dE5gH7jK9mN1pQ3sT5vW7yZ"


def found(text):
    return [text[d.start : d.end] for d in det.scan(text)]


KEYS = [
    "AKIA" + "ABCDEFGH12345678",
    "ASIA" + "ABCDEFGH12345678",
    "sk-" + A[:20] + A[:10],
    "sk-proj-" + A + A,
    "sk_live_" + A[:24],
    "sk_test_" + A[:24],
    "rk_live_" + A[:24],
    "ghp_" + (A + A)[:36],
    "gho_" + (A + A)[:36],
    "ghs_" + (A + A)[:36],
    "github_pat_" + A[:22] + "_" + (A + A + A)[:59],
    "postgres://app:pw12345@db.internal:5432/appdb",
    "mongodb+srv://u:secretpw@cluster0.example.test/db",
    "redis://:pw12345@cache.example.test:6379",
    "amqp://guest:guestpw@mq.example.org:5672/",
]


@pytest.mark.parametrize("key", KEYS)
def test_detected(key):
    assert found(f"token {key} end") == [key]


def test_private_key_block_whole_span():
    block = "-----BEGIN RSA PRIVATE KEY-----\nQUJDREVGRw==\nabcdef\n-----END RSA PRIVATE KEY-----"
    text = f"key:\n{block}\nthanks"
    assert found(text) == [block]


def test_unterminated_private_key_runs_to_end():
    text = "x -----BEGIN PRIVATE KEY-----\nQUJDREVG\nmore"
    assert found(text) == ["-----BEGIN PRIVATE KEY-----\nQUJDREVG\nmore"]


def test_connection_string_excludes_trailing_punctuation():
    text = "use postgres://app:pw12345@db.internal/appdb."
    assert found(text) == ["postgres://app:pw12345@db.internal/appdb"]


@pytest.mark.parametrize(
    "text",
    [
        "sk-short",
        "AKIA123",
        "AKIA" + "a" * 16,
        "ghp_tooshort",
        "sk_live_abc",
        "task-force-" + "a" * 30,
        "-----BEGIN PUBLIC KEY-----\nabc\n-----END PUBLIC KEY-----",
        "postgres://localhost:5432/appdb",
        "https://user:pass@example.com/x",
        "mysql://dbhost.example.test/appdb",
    ],
)
def test_near_misses(text):
    assert found(text) == []
