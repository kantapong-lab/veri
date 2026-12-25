import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from veri.api.app import create_app
from veri.api.config import Config

REVIEW = json.loads(
    (Path(__file__).resolve().parents[1] / "fixtures" / "cybersecurity_monitor_review.json").read_text(
        encoding="utf-8"
    )
)
FIREWALL_PILOT = {
    case["id"]: case["text"]
    for case in json.loads(
        (Path(__file__).resolve().parents[1] / "fixtures" / "cybersecurity_docker_pilot.json").read_text(
            encoding="utf-8"
        )
    )["cases"]
    if case["group"] == "Firewall rules"
}


@pytest.mark.parametrize("case", REVIEW["cases"], ids=lambda case: case["id"])
def test_monitor_review_snippets(make_client, case):
    client = make_client(internal_domains=(REVIEW["internal_domains"],))
    text = case["text"]
    response = client.post("/v1/guard/input", json={"text": text, "profile": "monitor"})
    assert response.status_code == 200
    result = response.json()
    expected = case["expected"]
    types = {d["type"] for d in expected}
    expected_action = "BLOCK" if "SECRET" in types else "MASK" if types else "ALLOW"
    assert result["action"] == expected_action
    assert result["sanitized_text"] == text
    assert result["mask_map"] == {}
    actual = []
    for detection in result["detections"]:
        assert detection["action"] == "LOG_ONLY"
        span = detection["span"]
        actual.append({"type": detection["type"], "value": text[span["start"]:span["end"]]})
    assert actual == expected


@pytest.mark.parametrize(
    ("text", "value"),
    [
        ("Authorization: Bearer opaque.test.value", "opaque.test.value"),
        ('{"Proxy-Authorization": "Basic dGVzdDp2YWx1ZQ=="}', "dGVzdDp2YWx1ZQ=="),
        ("Cookie: session_id=abc_def-37", "abc_def-37"),
        ("Set-Cookie: app_session=a1b2c3; Path=/; HttpOnly", "a1b2c3"),
        ("export DB_PASSWORD='tea pot + 73'", "tea pot + 73"),
        ('{"refreshToken": "arbitrary-value"}', "arbitrary-value"),
        ("X-API-Key: plainKey-42", "plainKey-42"),
        ("Cookie: theme=arbitrary-session-value", "arbitrary-session-value"),
        ("auth.token=arbitrary-session-value", "arbitrary-session-value"),
    ],
)
def test_contextual_credentials_block(client, text, value):
    result = client.post("/v1/guard/input", json={"text": text}).json()
    assert result["action"] == "BLOCK"
    assert result["sanitized_text"] == ""
    assert result["mask_map"] == {}
    (detection,) = result["detections"]
    assert detection["type"] == "SECRET"
    span = detection["span"]
    assert text[span["start"]:span["end"]] == value


def test_environment_config_masks_urls_and_bare_hosts(monkeypatch, audit_path):
    monkeypatch.setenv("VERI_INTERNAL_DOMAINS", " .CORP.example., svc.cluster.local ")
    monkeypatch.setenv("VERI_AUDIT_LOG_PATH", str(audit_path))
    client = TestClient(create_app())
    url = "https://Db.Corp.Example:8443/admin?mode=detail#section"
    text = f"ลอง ({url}) or dns.svc.cluster.local."
    result = client.post("/v1/guard/input", json={"text": text}).json()
    assert result["action"] == "MASK"
    assert result["sanitized_text"] == "ลอง ([INTERNAL_HOST_1]) or [INTERNAL_HOST_2]."
    assert result["mask_map"] == {"[INTERNAL_HOST_1]": url, "[INTERNAL_HOST_2]": "dns.svc.cluster.local"}
    audit = audit_path.read_text(encoding="utf-8")
    assert json.loads(audit)["counts"] == {"INTERNAL_HOST": 2}
    assert url not in audit and "dns.svc.cluster.local" not in audit


def test_internal_url_with_credential_blocks_and_monitor_preserves_input(make_client):
    client = make_client(internal_domains=("corp.example",))
    text = "Authorization: Bearer opaque-value\npostgres://user:passphrase@db.corp.example/db"
    result = client.post("/v1/guard/input", json={"text": text}).json()
    assert result["action"] == "BLOCK"
    assert [d["type"] for d in result["detections"]] == ["SECRET", "SECRET"]
    monitored = client.post("/v1/guard/input", json={"text": text, "profile": "monitor"}).json()
    assert monitored["action"] == "BLOCK"
    assert monitored["sanitized_text"] == text
    assert all(d["action"] == "LOG_ONLY" for d in monitored["detections"])


def test_public_lookalikes_and_credential_references_are_allowed(make_client):
    client = make_client(internal_domains=("corp.example",))
    text = (
        "https://corp.example.public.example corp.example123 notcorp.example "
        "https://corp.example@public.example/help\n"
        "DB_PASSWORD=${DB_PASSWORD}\nAPI_KEY=placeholder\naccess_token: null"
    )
    result = client.post("/v1/guard/input", json={"text": text}).json()
    assert result["action"] == "ALLOW"


def test_internal_masking_is_opt_in(make_client):
    text = "https://corp.example"
    assert make_client().post("/v1/guard/input", json={"text": text}).json()["action"] == "ALLOW"
    monitored = make_client(internal_domains=("corp.example",)).post(
        "/v1/guard/input", json={"text": text, "profile": "monitor"}
    ).json()
    assert monitored["action"] == "MASK"
    assert monitored["sanitized_text"] == text
    assert monitored["detections"][0]["action"] == "LOG_ONLY"


def test_invalid_domain_fails_on_app_creation():
    with pytest.raises(ValueError, match="VERI_INTERNAL_DOMAINS"):
        create_app(Config(internal_domains=("https://corp.example",)))


def test_private_ips_are_detected_without_an_internal_domain_list(client):
    text = "Target http://172.20.14.9:8080/healthz and prefix fd12:3456:789a::/48"
    result = client.post("/v1/guard/input", json={"text": text}).json()
    assert result["action"] == "MASK"
    assert result["sanitized_text"] == "Target http://[PRIVATE_IP_1]:8080/healthz and prefix [PRIVATE_IP_2]"
    assert result["mask_map"] == {"[PRIVATE_IP_1]": "172.20.14.9", "[PRIVATE_IP_2]": "fd12:3456:789a::/48"}
    assert [d["type"] for d in result["detections"]] == ["PRIVATE_IP", "PRIVATE_IP"]

    result = client.post("/v1/guard/input", json={"text": text, "profile": "monitor"}).json()
    assert result["action"] == "MASK"
    assert result["sanitized_text"] == text
    assert result["mask_map"] == {}
    assert [(d["type"], d["action"]) for d in result["detections"]] == [("PRIVATE_IP", "LOG_ONLY")] * 2


@pytest.mark.parametrize(
    ("text", "policy_span", "top_action"),
    [
        (FIREWALL_PILOT["firewall-policy-export"], "deny", "ALLOW"),
        (FIREWALL_PILOT["firewall-deny-rule"], "deny", "MASK"),
        (FIREWALL_PILOT["firewall-change-ticket"], "outbound allow rule", "MASK"),
        (FIREWALL_PILOT["firewall-deny-log"], None, "MASK"),
        ("CHG-DEMO-61: allow traffic from staging to build-workers.", "allow", "ALLOW"),
        ('{"timestamp":"09:42","rule":"egress","source":"staging","action":"deny"}', None, "ALLOW"),
        ("Change request: update the firewall rule after the review.", None, "ALLOW"),
    ],
)
def test_firewall_policy_findings_only_appear_in_monitor(make_client, text, policy_span, top_action):
    client = make_client(internal_domains=("corp.example",))
    strict = client.post("/v1/guard/input", json={"text": text, "profile": "strict_pdpa"}).json()
    response = client.post("/v1/guard/input", json={"text": text, "profile": "monitor"})
    assert response.status_code == 200
    monitor = response.json()
    assert monitor["action"] == strict["action"] == top_action
    assert monitor["sanitized_text"] == text
    assert monitor["mask_map"] == {}
    assert all(d["action"] == "LOG_ONLY" for d in monitor["detections"])
    assert all(d["type"] != "FIREWALL_POLICY" for d in strict["detections"])

    findings = [d for d in monitor["detections"] if d["type"] == "FIREWALL_POLICY"]
    spans = [text[d["span"]["start"]:d["span"]["end"]] for d in findings]
    assert spans == ([] if policy_span is None else [policy_span])
    strict_spans = [(d["type"], d["span"]) for d in strict["detections"]]
    monitor_spans = [(d["type"], d["span"]) for d in monitor["detections"] if d["type"] != "FIREWALL_POLICY"]
    assert monitor_spans == strict_spans


@pytest.mark.parametrize(
    ("text", "domains", "finding"),
    [
        ("Security ticket SEC-42: obsolete TLS policy on reports.corp.example.", ("corp.example",), "obsolete TLS policy"),
        ("Security ticket SEC-42: obsolete TLS policy on reports.corp.example.", (), None),
        ('{"scanner":"demo","asset":"10.24.18.7","finding":"Expired TLS certificate"}', (), "Expired TLS certificate"),
        ("Scanner report\nTarget: 10.24.18.7\nFinding: Unsupported runtime release", (), "Unsupported runtime release"),
        ('{"scanner":"demo","asset":"www.example.org","finding":"Expired TLS certificate"}', ("corp.example",), None),
        ('{"scanner":"demo","asset":"10.24.18.7","status":"passed","finding":"Expired TLS certificate"}', (), None),
        ('{"scanner":"demo","asset":"10.24.18.7","title":"Routine inventory update"}', (), None),
        ("Public advisory: CVE-2025-81234. Internal asset inventory: reports.corp.example.", ("corp.example",), None),
        ("Scanner report\nAsset: 10.24.18.7\nFinding: CVE-2025-81234", (), None),
        ("Scanner report: no obsolete TLS policy found on reports.corp.example.", ("corp.example",), None),
        ("Incident handoff: maintenance on reports.corp.example is complete.", ("corp.example",), None),
    ],
)
def test_security_finding_requires_internal_asset_and_monitor(make_client, text, domains, finding):
    client = make_client(internal_domains=domains)
    response = client.post("/v1/guard/input", json={"text": text, "profile": "monitor"})
    assert response.status_code == 200
    monitor = response.json()
    strict = client.post("/v1/guard/input", json={"text": text, "profile": "strict_pdpa"}).json()
    assert monitor["action"] == strict["action"]
    assert monitor["sanitized_text"] == text
    assert monitor["mask_map"] == {}
    assert all(d["action"] == "LOG_ONLY" for d in monitor["detections"])
    assert all(d["type"] != "SECURITY_FINDING" for d in strict["detections"])
    observed = [
        text[d["span"]["start"]:d["span"]["end"]]
        for d in monitor["detections"] if d["type"] == "SECURITY_FINDING"
    ]
    assert observed == ([] if finding is None else [finding])
