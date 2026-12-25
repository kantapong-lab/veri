"""AC-10: no catastrophic backtracking; each detector under 100 ms on adversarial input."""
import time

import pytest

from veri.detectors import scan
from veri.detectors.internal_hosts import InternalHostDetector
from veri.detectors.public_key import public_key_spans
from veri.detectors.registry import DETECTORS

ADVERSARIAL = {
    "digit_run": "1" * 5000,
    "thai_digit_run": "๑" * 5000,
    "dash_run": "1-" * 3000,
    "space_run": "1 " * 3000,
    "separators": "-" * 5000,
    "spaces": " " * 5000,
    "dots": "0." * 3000,
    "at_run": "a@" * 3000,
    "local_run": "a" * 5000,
    "email_near_miss": "a" * 60 + "@" + "b." * 2000,
    "domain_labels": "x@" + "a." * 3000 + "1",
    "key_prefix": "sk-" + "a" * 5000,
    "credential_field_near_miss": "api-" * 1800 + "key",
    "unterminated_credential_quote": 'password="' + "\\x" * 4000,
    "aws_prefix": "AKIA" * 1500,
    "pem_begin": "-----BEGIN PRIVATE KEY-----" * 200,
    "pem_end_near": "-----BEGIN PRIVATE KEY-----\n" + "-----END PRIVATE KEY-" * 300,
    "conn_near": "postgres://" + "a:" * 2000,
    "conn_pw": "postgres://u:" + "p" * 5000,
    "bank_keyword": "account " + "1 " * 2500,
    "phone_near": "+66 " + "8 " * 2500,
    "mixed_prefix": "0" + "6" * 5000,
    "group_run": "123 " * 1500,
    "long_group_run": "บัญชี " + "123456789-" * 600,
    "uneven_mobile_run": "66 " + "8 123 " * 800,
    "uneven_mobile_near": "+66 812 345 " * 500,
    "scp_path_near": "a@example.com:" + "a" * 5000,
    "dotted_run": "1." * 3000,
    "spaced_dash_run": "1 - " * 1500,
    "separator_gap": "1" + " .-" * 2000 + "1",
    "trailing_separators": "1" + " .-" * 2000 + "x",
    "many_valid_ids": "1001.0000.1234.2, " * 300,
}


PUBLIC_KEY_ADVERSARIAL = {
    "begin_run": "-----BEGIN PUBLIC KEY-----" * 400,
    "unterminated_body": "-----BEGIN PUBLIC KEY-----" + "A \n" * 4000,
    "end_near": "-----BEGIN PUBLIC KEY-----\n" + "-----END PUBLIC KEY-" * 400,
    "ssh_run": "ssh-rsa " * 1500,
    "ssh_long_key": "ssh-rsa " + "A" * 10000,
}


@pytest.mark.parametrize("name", sorted(PUBLIC_KEY_ADVERSARIAL))
def test_public_key_filter_fast(name):
    text = PUBLIC_KEY_ADVERSARIAL[name]
    start = time.perf_counter()
    public_key_spans(text)
    assert (time.perf_counter() - start) * 1000 < 100


@pytest.mark.parametrize("name", sorted(ADVERSARIAL))
@pytest.mark.parametrize(
    "detector", (*DETECTORS, InternalHostDetector(("corp.example",))), ids=lambda d: d.type.value
)
def test_detector_fast(detector, name):
    text = ADVERSARIAL[name]
    start = time.perf_counter()
    detector.scan(text)
    assert (time.perf_counter() - start) * 1000 < 100


@pytest.mark.parametrize(
    "unit",
    ["(089) 765 4321 000001, ", "3071 000 000006@example.net, "],
    ids=["phone_overlap", "email_overlap"],
)
def test_full_scan_fast_with_many_merged_overlaps(unit):
    text = (unit * 100)[:2000]
    start = time.perf_counter()
    scan(text)
    assert (time.perf_counter() - start) * 1000 < 100


def test_full_scan_fast_on_2000_chars():
    text = ("1100100012342 0812345678 a@example.com 4111111111111111 " * 40)[:2000]
    start = time.perf_counter()
    scan(text)
    assert (time.perf_counter() - start) * 1000 < 100
