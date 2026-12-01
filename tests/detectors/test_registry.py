"""Overlap rule and sorting (detectors contract)."""
from veri.detectors import Detection, DetectionType, scan
from veri.detectors.registry import merge_overlaps

ID = "1100100012342"


def test_sorted_and_non_overlapping():
    text = f"{ID} 0812345678 a@example.com"
    out = scan(text)
    assert [d.type.value for d in out] == ["THAI_ID", "PHONE", "EMAIL"]
    assert all(a.end <= b.start for a, b in zip(out, out[1:]))


def test_secret_beats_email_inside_connection_string():
    text = "postgres://app:pw12345@db.internal:5432/appdb"
    out = scan(text)
    assert [d.type for d in out] == [DetectionType.SECRET]
    assert (out[0].start, out[0].end) == (0, len(text))


def test_thai_id_beats_bank_account_prefix():
    out = scan("บัญชี 1-1001-00012-34-2")
    assert [d.type for d in out] == [DetectionType.THAI_ID]


def test_bank_beats_phone():
    out = scan("บัญชี 0812345678")
    assert [d.type for d in out] == [DetectionType.BANK_ACCOUNT]


def test_overlapping_matches_of_one_type_become_their_union():
    T = DetectionType.PHONE
    got = merge_overlaps([Detection(T, 10, 14, 0.9), Detection(T, 0, 5, 0.9), Detection(T, 3, 12, 0.9)])
    assert got == [Detection(T, 0, 14, 0.9)]


def test_detection_holds_no_value():
    (d,) = scan(ID)
    assert set(vars(d)) == {"type", "start", "end", "confidence"}
