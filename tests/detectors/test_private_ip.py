import pytest

from veri.detectors.private_ip import PrivateIPDetector


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("src=10.24.18.7", "10.24.18.7"),
        ("destination 172.31.255.255:8080", "172.31.255.255"),
        ("network=192.168.41.0/24.", "192.168.41.0/24"),
        ("connect to http://172.20.14.9/24", "172.20.14.9"),
        ("source [FD12:3456:789A::30]:443", "FD12:3456:789A::30"),
        ("route fd12:3456:789a::/48", "fd12:3456:789a::/48"),
        ("network fc00::/7", "fc00::/7"),
        ("address fd00::", "fd00::"),
        ("mapped ::ffff:10.24.18.7", "::ffff:10.24.18.7"),
    ],
)
def test_detects_private_ip_and_cidr_spans(text, value):
    (match,) = PrivateIPDetector().scan(text)
    assert text[match.start:match.end] == value
    assert match.type == PrivateIPDetector.type


@pytest.mark.parametrize(
    "text",
    [
        "172.15.10.3 172.32.10.3 8.8.8.8",
        "127.0.0.1 169.254.20.25 100.64.0.1",
        "192.0.2.35/24 2001:db8::10 ::1 fe80::30",
        "10.0.0.0/7 fd00::/6",
        "10.24.18.7/33 fd12::/129",
        "10.24.18.256 10.24.18.7.example.org",
        "10.24.18.7.11 2001:db8::10.24.18.7",
    ],
)
def test_other_ranges_and_malformed_ip_literals_are_ignored(text):
    assert PrivateIPDetector().scan(text) == []
