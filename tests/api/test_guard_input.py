"""AC-11, AC-14 (HTTP), AC-15, AC-16, AC-17."""
import json
import re

ID = "1100100012342"
EMAIL = "somchai@example.com"
PHONE = "0812345678"
CARD = "4111111111111111"


def post(client, body, **kw):
    return client.post("/v1/guard/input", json=body, **kw)


def test_ac11_response_shape(client):
    text = f"ID is {ID}"
    r = post(client, {"text": text, "profile": "strict_pdpa"})
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"request_id", "action", "latency_ms", "detections", "sanitized_text", "mask_map"}
    assert re.fullmatch(r"[0-9a-f]{32}", body["request_id"])
    assert r.headers["x-request-id"] == body["request_id"]
    assert body["action"] == "MASK"
    assert isinstance(body["latency_ms"], (int, float))
    assert body["detections"] == [
        {"type": "THAI_ID", "confidence": 0.99, "span": {"start": 6, "end": 19}, "action": "MASK"}
    ]
    assert body["sanitized_text"] == "ID is [THAI_ID_1]"
    assert body["mask_map"] == {"[THAI_ID_1]": ID}


def test_profile_defaults_to_strict_pdpa(client):
    body = post(client, {"text": f"mail {EMAIL}"}).json()
    assert body["action"] == "MASK" and EMAIL not in body["sanitized_text"]


def test_ac12_card_blocks_over_http(client):
    body = post(client, {"text": f"card {CARD}", "profile": "strict_pdpa"}).json()
    assert body["action"] == "BLOCK" and body["sanitized_text"] == "" and body["mask_map"] == {}
    assert body["detections"][0]["type"] == "CREDIT_CARD"


def test_ac13_monitor_over_http(client):
    text = f"{ID} {PHONE} {EMAIL}"
    body = post(client, {"text": text, "profile": "monitor"}).json()
    assert body["sanitized_text"] == text and body["mask_map"] == {}
    assert body["action"] == "MASK"
    assert {d["action"] for d in body["detections"]} == {"LOG_ONLY"}


def test_ac14_allow(client):
    body = post(client, {"text": "nothing to see"}).json()
    assert body["action"] == "ALLOW" and body["sanitized_text"] == "nothing to see"
    assert body["detections"] == [] and body["mask_map"] == {}


def test_ac14_empty_text_allowed(client):
    assert post(client, {"text": ""}).json()["action"] == "ALLOW"


# ---- AC-15
def assert_error(r, status, code):
    assert r.status_code == status
    body = r.json()
    assert body["error"]["code"] == code
    assert re.fullmatch(r"[0-9a-f]{32}", body["request_id"])
    return body


def test_ac15_missing_text(client):
    assert_error(post(client, {}), 422, "validation_error")


def test_ac15_wrong_type(client):
    assert_error(post(client, {"text": 123}), 422, "validation_error")
    assert_error(post(client, {"text": None}), 422, "validation_error")


def test_ac15_unknown_profile_and_extra_field(client):
    assert_error(post(client, {"text": "a", "profile": "nope"}), 422, "validation_error")
    assert_error(post(client, {"text": "a", "x": 1}), 422, "validation_error")


def test_ac15_invalid_json(client):
    r = client.post("/v1/guard/input", content=b"{bad", headers={"content-type": "application/json"})
    assert_error(r, 422, "validation_error")


def test_ac15_422_does_not_echo_input(client):
    secret = "AKIA" + "ABCDEFGH12345678"
    r = post(client, {"text": 5, "profile": secret})
    assert r.status_code == 422
    assert secret not in r.text and '"input"' not in r.text


def test_ac15_text_over_limit_413(make_client):
    c = make_client(max_text_chars=50)
    assert post(c, {"text": "a" * 50}).status_code == 200
    assert_error(post(c, {"text": "a" * 51}), 413, "payload_too_large")


def test_ac15_body_over_limit_413_before_parsing(make_client):
    c = make_client(max_body_bytes=100)
    r = c.post("/v1/guard/input", content=b"x" * 500, headers={"content-type": "application/json"})
    assert_error(r, 413, "payload_too_large")


def test_unknown_route_and_method_use_error_shape(client):
    assert_error(client.get("/nope"), 404, "not_found")
    assert_error(client.get("/v1/guard/input"), 405, "method_not_allowed")


def test_unexpected_failure_is_generic_500(make_client, monkeypatch):
    import veri.api.routes as routes

    def boom(*a, **k):
        raise RuntimeError("secret internals " + ID)

    monkeypatch.setattr(routes, "guard", boom)
    r = post(make_client(), {"text": "hi"})
    body = assert_error(r, 500, "internal_error")
    assert "secret internals" not in r.text and "Traceback" not in r.text
    assert body["error"]["message"] == "Internal server error"


# ---- AC-16
def test_ac16_healthz(client):
    r = client.get("/healthz")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_healthz_503_when_audit_unwritable(make_client, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    c = make_client(audit_log_path=blocker / "sub" / "audit.jsonl")
    r = c.get("/healthz")
    assert r.status_code == 503 and r.json() == {"status": "unavailable"}


# ---- AC-17
def read_lines(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_ac17_one_line_per_request_without_raw_values(client, audit_path):
    text = f"id {ID}, mail {EMAIL}, tel {PHONE}, card {CARD}"
    r = post(client, {"text": text, "profile": "strict_pdpa"})
    post(client, {"text": "clean"})
    raw = audit_path.read_text(encoding="utf-8")
    lines = read_lines(audit_path)
    assert len(lines) == 2
    first = lines[0]
    assert first["request_id"] == r.json()["request_id"]
    assert first["profile"] == "strict_pdpa" and first["action"] == "BLOCK"
    assert first["types"] == ["CREDIT_CARD", "EMAIL", "PHONE", "THAI_ID"]
    assert first["counts"] == {"CREDIT_CARD": 1, "EMAIL": 1, "PHONE": 1, "THAI_ID": 1}
    assert first["text_len"] == len(text) and first["privacy_mode"] is True
    assert first["ts"].endswith("Z") and "latency_ms" in first
    assert "spans" not in first
    for forbidden in (ID, EMAIL, PHONE, CARD, text, "[EMAIL_1]", "sanitized_text", "mask_map"):
        assert forbidden not in raw
    assert lines[1]["action"] == "ALLOW" and lines[1]["types"] == []


def test_privacy_mode_off_adds_spans_only(make_client, audit_path):
    c = make_client(privacy_mode=False)
    post(c, {"text": f"mail {EMAIL}"})
    (line,) = read_lines(audit_path)
    assert line["privacy_mode"] is False
    assert line["spans"] == [{"type": "EMAIL", "start": 5, "end": 5 + len(EMAIL)}]
    assert EMAIL not in audit_path.read_text(encoding="utf-8")


def test_rejections_and_health_are_not_audited(client, audit_path):
    post(client, {})
    client.get("/healthz")
    assert not audit_path.exists() or audit_path.read_text() == ""


def test_audit_failure_fails_open(make_client, tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("x")
    c = make_client(audit_log_path=blocker / "sub" / "audit.jsonl")
    assert post(c, {"text": "hello"}).status_code == 200
