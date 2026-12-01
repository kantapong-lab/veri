"""AC-6: email."""
import pytest

from veri.detectors.email import EmailDetector

det = EmailDetector()


def found(text):
    return [text[d.start : d.end] for d in det.scan(text)]


@pytest.mark.parametrize(
    "value",
    ["somchai@example.com", "a.b+tag@mail.example.org", "x_y-z@shop.example.test", "n99@a.b.co"],
)
def test_valid(value):
    assert found(f"mail {value}.") == [value]


def test_glued_to_thai():
    assert found("อีเมลsomchai@example.comครับ") == ["somchai@example.com"]


@pytest.mark.parametrize(
    "text",
    ["meet @ 5pm", "@handle", "a@b", "user@localhost", "foo@.com", "x@y.z", "me@example", "name@"],
)
def test_not_email(text):
    assert found(text) == []
