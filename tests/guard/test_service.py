"""AC-12, AC-13, AC-14: profiles and masking."""
import pytest

from veri.guard import Action, Profile, guard
from veri.guard.masking import mask, restore

ID = "1100100012342"
CARD = "4111111111111111"
KEY = "AKIA" + "ABCDEFGH12345678"


@pytest.mark.parametrize(
    "text,placeholder",
    [
        (f"id {ID} end", "[THAI_ID_1]"),
        ("tel 0812345678 end", "[PHONE_1]"),
        ("mail a@example.com end", "[EMAIL_1]"),
        ("บัญชี 1234567890 end", "[BANK_ACCOUNT_1]"),
    ],
)
def test_strict_masks_pii_and_restores(text, placeholder):
    r = guard(text, Profile.STRICT_PDPA)
    assert r.action is Action.MASK
    assert placeholder in r.sanitized_text
    assert list(r.mask_map) == [placeholder]
    assert restore(r.sanitized_text, r.mask_map) == text
    assert all(g.action is Action.MASK for g in r.detections)


@pytest.mark.parametrize("text", [f"card {CARD}", f"key {KEY}"])
def test_strict_blocks_card_and_secret(text):
    r = guard(text, Profile.STRICT_PDPA)
    assert r.action is Action.BLOCK
    assert r.sanitized_text == ""
    assert r.mask_map == {}
    assert r.detections and all(g.action is Action.BLOCK for g in r.detections)


def test_block_wins_over_mask_and_lists_every_detection():
    r = guard(f"{ID} {CARD} a@example.com", Profile.STRICT_PDPA)
    assert r.action is Action.BLOCK
    assert [g.action for g in r.detections] == [Action.MASK, Action.BLOCK, Action.MASK]


def test_placeholders_count_per_type_in_order():
    r = guard("a@example.com b@example.com 0812345678", Profile.STRICT_PDPA)
    assert r.sanitized_text == "[EMAIL_1] [EMAIL_2] [PHONE_1]"
    assert r.mask_map["[EMAIL_2]"] == "b@example.com"


def test_existing_placeholder_index_is_skipped_and_restore_exact():
    text = "[EMAIL_1] and a@example.com"
    r = guard(text, Profile.STRICT_PDPA)
    assert r.sanitized_text == "[EMAIL_1] and [EMAIL_2]"
    assert restore(r.sanitized_text, r.mask_map) == text


def test_no_deduplication():
    text, m = mask("a@example.com a@example.com", __import__("veri.detectors", fromlist=["scan"]).scan("a@example.com a@example.com"))
    assert text == "[EMAIL_1] [EMAIL_2]" and len(m) == 2


@pytest.mark.parametrize(
    "text",
    [f"id {ID}", "tel 0812345678", "mail a@example.com", "บัญชี 1234567890", f"card {CARD}", f"key {KEY}"],
)
def test_monitor_never_changes_text_and_reports_strict_action(text):
    strict = guard(text, Profile.STRICT_PDPA)
    mon = guard(text, Profile.MONITOR)
    assert mon.sanitized_text == text
    assert mon.mask_map == {}
    assert mon.detections and all(g.action is Action.LOG_ONLY for g in mon.detections)
    assert mon.action is strict.action


def test_no_detections_is_allow_in_both_profiles():
    for p in Profile:
        r = guard("hello world, nothing here", p)
        assert r.action is Action.ALLOW
        assert r.sanitized_text == "hello world, nothing here"
        assert r.detections == [] and r.mask_map == {}


def test_empty_text():
    assert guard("", Profile.STRICT_PDPA).action is Action.ALLOW
