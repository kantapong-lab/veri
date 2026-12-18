"""HTTP contract for an enabled person-name detector."""
from fastapi.testclient import TestClient

from veri.api.app import create_app
from veri.api.config import Config
from veri.detectors.types import Detection, DetectionType


NAME = "มาลี สายลม"


class TestNameDetector:
    type = DetectionType.PERSON_NAME

    def scan(self, text: str) -> list[Detection]:
        start = text.find(NAME)
        return [Detection(self.type, start, start + len(NAME), 0.9)] if start >= 0 else []


def test_person_name_masking_and_monitor(tmp_path):
    audit = tmp_path / "audit.jsonl"
    app = create_app(Config(audit_log_path=str(audit)))
    app.state.person_names = TestNameDetector()
    text = f"ผู้ประสานงานชื่อคุณ{NAME} ติดต่อได้ช่วงบ่าย"
    start = text.index(NAME)
    with TestClient(app) as client:
        strict = client.post("/v1/guard/input", json={"text": text})
        monitor = client.post("/v1/guard/input", json={"text": text, "profile": "monitor"})
    assert strict.status_code == monitor.status_code == 200
    masked, observed = strict.json(), monitor.json()
    detection = {
        "type": "PERSON_NAME", "confidence": 0.9,
        "span": {"start": start, "end": start + len(NAME)}, "action": "MASK",
    }
    assert masked["action"] == observed["action"] == "MASK"
    assert masked["sanitized_text"] == text.replace(NAME, "[PERSON_NAME_1]")
    assert masked["mask_map"] == {"[PERSON_NAME_1]": NAME}
    assert masked["detections"] == [detection]
    assert observed["sanitized_text"] == text and observed["mask_map"] == {}
    assert observed["detections"] == [{**detection, "action": "LOG_ONLY"}]
    assert NAME not in audit.read_text(encoding="utf-8")


def test_configured_model_reports_unavailable_before_startup(tmp_path):
    config = Config(audit_log_path=str(tmp_path / "audit.jsonl"), person_name_model_dir="unloaded")
    app = create_app(config)
    # A TestClient without its lifespan context simulates startup not being run.
    response = TestClient(app).post("/v1/guard/input", json={"text": NAME})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "model_unavailable"
