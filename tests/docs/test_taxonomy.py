"""AC-1: taxonomy lists id, severity, PDPA relevance, example, validator, per-profile action."""
from pathlib import Path

from veri.detectors.types import DetectionType
from veri.guard.profiles import MONITOR_ACTIONS, STRICT_PDPA_ACTIONS

DOC = Path(__file__).resolve().parents[2] / "docs" / "taxonomy.md"


def table_rows():
    rows = {}
    header = None
    for line in DOC.read_text(encoding="utf-8").splitlines():
        if line.startswith("| id |"):
            header = [c.strip() for c in line.strip("|").split("|")]
        elif header and line.startswith("| `"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            rows[cells[0].strip("`")] = dict(zip(header, cells))
    return header, rows


def test_ac1_columns_and_every_type():
    header, rows = table_rows()
    assert header == ["id", "severity", "PDPA relevance", "example", "validator", "`monitor` action", "`strict_pdpa` action"]
    assert set(rows) == {t.value for t in DetectionType}
    for row in rows.values():
        assert all(row[col] for col in header)


def test_ac1_actions_match_the_profile_tables():
    _, rows = table_rows()
    for t in DetectionType:
        assert rows[t.value]["`monitor` action"].strip("`") == MONITOR_ACTIONS[t].value
        assert rows[t.value]["`strict_pdpa` action"].strip("`") == STRICT_PDPA_ACTIONS[t].value
