"""Exclusion rules must not hide PII or secrets placed next to the excluded construct."""
import base64
import re
from pathlib import Path

import pytest

from veri.detectors import scan
from veri.eval.benchmark import load

HOLDOUT = Path(__file__).resolve().parents[2] / "data" / "holdout_v1.jsonl"
CARD = "4111 1111 1111 1111"
TOKEN = "ghp_" + "aB3dE5gH7jK9mN1pQ3sT5vW7yZ2cF4hJ6kL8"
BEGIN = "-----BEGIN PUBLIC KEY-----"
END = "-----END PUBLIC KEY-----"
EC_DER = bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d03010703420004") + bytes(range(64))


def b64(data):
    return base64.b64encode(data).decode()


def ssh_blob(algorithm, *fields):
    parts = (algorithm.encode(), *fields)
    return b64(b"".join(len(p).to_bytes(4, "big") + p for p in parts))


def found(text):
    return [(d.type.value, text[d.start : d.end]) for d in scan(text)]


@pytest.mark.parametrize(
    "text",
    [
        f"{BEGIN}\ncard {CARD}",
        f"{BEGIN}\ncard {CARD}\n{END}",
        f"{BEGIN}\n{CARD}\n{END}",
        f"{BEGIN}\n4111111111111111\n{END}",
        f"{BEGIN}\nMIIB4111111111111111\n{END}",
        f"ssh-rsa AAAAAAAAAAAAAAAAAAAA {CARD}",
    ],
)
def test_b17_card_is_not_hidden_by_fake_public_key_material(text):
    assert "CREDIT_CARD" in [kind for kind, _ in found(text)]


@pytest.mark.parametrize(
    "key",
    ["AAAAAAAAAAAAAAAAAAAA", ssh_blob("ssh-ed25519", bytes(range(32)))],
)
def test_b17_token_in_ssh_comment_is_still_a_secret(key):
    assert ("SECRET", TOKEN) in found(f"ssh-ed25519 {key} {TOKEN}")


def test_b17_unterminated_header_does_not_hide_a_later_token():
    assert ("SECRET", TOKEN) in found(f"{BEGIN}\nnotes\ntoken {TOKEN}")


def test_b17_email_after_a_fake_ssh_blob_is_found():
    assert found("ssh-rsa AAAAAAAAAAAAAAAAAAAA alice@example.com") == [("EMAIL", "alice@example.com")]


def test_b17_well_formed_public_keys_stay_clean():
    pem = f"{BEGIN}\n{b64(EC_DER)[:64]}\n{b64(EC_DER)[64:]}\n{END}"
    ssh = f"ssh-ed25519 {ssh_blob('ssh-ed25519', bytes(range(32)))} dev@laptop.example.com"
    assert found(f"keys:\n{pem}\n{ssh}\nend") == []


@pytest.mark.parametrize(
    "text",
    [
        "https://app.example.test/join?email=alice@example.com",
        "https://app.example.test/u/alice@example.com",
        "https://app.example.test#alice@example.com",
        '{"site":"https://a.test","mail":"alice@example.com"}',
        "{'site':'https://a.test','mail':'alice@example.com'}",
        "https://a.test,alice@example.com",
        "<https://a.test>alice@example.com",
        "alice@example.com:Passw0rd",
        "alice@example.com:hunter2.x",
        "alice@example.com:-9fKq",
    ],
)
def test_b18_email_near_a_url_or_colon_is_found(text):
    assert ("EMAIL", "alice@example.com") in found(text)


@pytest.mark.parametrize(
    "text",
    [
        "git@git.example.org:acme/widgets.git",
        "deploy@host.example.com:~/releases",
        "deploy@host.example.com:/srv/app",
        "git@host.example.com:widgets.git",
        "https://user@example.com/path",
    ],
)
def test_b18_scp_remotes_and_userinfo_stay_excluded(text):
    assert found(text) == []


@pytest.mark.parametrize(
    "text,value",
    [
        ("โอนให้ +66812345678", "+66812345678"),
        ("โอนให้ 66812345678", "66812345678"),
        ("พร้อมเพย์ +66912345670", "+66912345670"),
        ("transfer to 66 812345670", "66 812345670"),
    ],
)
def test_b19_weak_cue_leaves_66_forms_to_phone(text, value):
    assert found(text) == [("PHONE", value)]


def test_b22_holdout_email_labels_use_reserved_domains():
    reserved = re.compile(r"(?:^|\.)(?:example\.(?:com|org|net)|test|example)$")
    real = [
        (row.id, row.text[label.start : label.end])
        for row in load(HOLDOUT)
        for label in row.labels
        if label.type == "EMAIL" and not reserved.search(row.text[label.start : label.end].rpartition("@")[2])
    ]
    assert real == []


@pytest.mark.parametrize("password", ["123456", "12345678", "secret", "pass", "pwd"])
def test_weak_real_connection_passwords_are_secrets(password):
    url = f"postgres://admin:{password}@prod-db/app"
    assert ("SECRET", url) in found(url)
