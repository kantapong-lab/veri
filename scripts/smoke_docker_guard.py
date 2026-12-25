"""Build VERI and verify the cybersecurity guard over HTTP in Docker."""
from __future__ import annotations

import json
import subprocess
import time
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
IMAGE = "veri:docker-smoke"
DOMAIN = "corp.example"
STRICT_ACTIONS = {
    "SECRET": "BLOCK",
    "INTERNAL_HOST": "MASK",
    "PRIVATE_IP": "MASK",
    "EMAIL": "MASK",
    "FIREWALL_POLICY": "ALLOW",
    "SECURITY_FINDING": "ALLOW",
}
INTERNAL_URL = "https://db.corp.example:8443/admin?view=status#summary"
INTERNAL_LINE = f"Check {INTERNAL_URL}"
THREE_URLS = (
    f"Internal: {INTERNAL_URL}\n"
    "Public: https://www.example.org/docs\n"
    "Lookalike: https://corp.example.public.example/docs"
)


@dataclass(frozen=True)
class Finding:
    type: str
    value: str
    context: str | None = None
    requires_internal_domains: bool = False


@dataclass(frozen=True)
class Case:
    name: str
    text: str
    findings: tuple[Finding, ...]


CREDENTIALS = (
    Case("bearer", "Authorization: Bearer synthetic-smoke-token-47", (Finding("SECRET", "synthetic-smoke-token-47"),)),
    Case("basic", "Authorization: Basic c21va2U6c3ludGhldGljLTQ3", (Finding("SECRET", "c21va2U6c3ludGhldGljLTQ3"),)),
    Case("cookie", "Cookie: session_id=synthetic-session-47", (Finding("SECRET", "synthetic-session-47"),)),
    Case("config-password", 'DB_PASSWORD="synthetic sample 42!"', (Finding("SECRET", "synthetic sample 42!"),)),
    Case("api-key", "X-API-Key: synthetic-api-key-47", (Finding("SECRET", "synthetic-api-key-47"),)),
)
INTERNAL_FINDING = Finding("INTERNAL_HOST", INTERNAL_URL)
CASES = (
    *CREDENTIALS,
    *(
        Case(f"{case.name}+internal-url", f"{case.text}\n{INTERNAL_LINE}", (*case.findings, INTERNAL_FINDING))
        for case in CREDENTIALS
    ),
    Case("internal-url", INTERNAL_LINE, (INTERNAL_FINDING,)),
    Case("internal-public-lookalike", THREE_URLS, (INTERNAL_FINDING,)),
    Case(
        "scanner-finding-private-ip",
        '{"scanner":"demo","asset":"10.24.18.7","finding":"Expired TLS certificate"}',
        (Finding("PRIVATE_IP", "10.24.18.7"), Finding("SECURITY_FINDING", "Expired TLS certificate")),
    ),
    Case("public-advisory", "Public advisory: CVE-2025-81234. See https://www.example.org/advisories.", ()),
)


def load_cases(path: Path) -> tuple[Case, ...]:
    fixture = json.loads(path.read_text(encoding="utf-8"))
    if fixture["internal_domains"] != DOMAIN:
        raise ValueError(f"{path.name} must use the smoke test domain {DOMAIN}")
    return tuple(
        Case(row["id"], row["text"], tuple(Finding(**label) for label in row["expected"]))
        for row in fixture["cases"]
    )


def docker(*args: str, capture: bool = False) -> str:
    result = subprocess.run(
        ["docker", *args], cwd=ROOT, check=True, text=True, stdout=subprocess.PIPE if capture else None
    )
    return result.stdout.strip() if capture else ""


def wait_for_health(base_url: str) -> None:
    deadline = time.monotonic() + 15
    while time.monotonic() < deadline:
        try:
            with urlopen(f"{base_url}/healthz", timeout=2) as response:
                if response.status == 200 and json.load(response) == {"status": "ok"}:
                    return
        except OSError:
            pass
        time.sleep(0.25)
    raise RuntimeError("VERI did not become healthy")


def check_case(base_url: str, case: Case, profile: str, domains_set: bool) -> None:
    monitor = profile == "monitor"
    spans = []
    for finding in case.findings:
        if not domains_set and (finding.type == "INTERNAL_HOST" or finding.requires_internal_domains):
            continue
        strict_action = STRICT_ACTIONS[finding.type]
        if not monitor and strict_action == "ALLOW":
            continue
        context = finding.context or finding.value
        if not finding.value or case.text.count(context) != 1 or context.count(finding.value) != 1:
            raise ValueError(f"{case.name}: ambiguous expected span for {finding}")
        start = case.text.index(context) + context.index(finding.value)
        spans.append((start, start + len(finding.value), finding.type, strict_action))
    spans.sort()
    detections = [
        {"type": kind, "action": "LOG_ONLY" if monitor else action, "span": {"start": start, "end": end}}
        for start, end, kind, action in spans
    ]

    strict_actions = {span[3] for span in spans}
    action = "ALLOW"
    if "BLOCK" in strict_actions:
        action = "BLOCK"
    elif "MASK" in strict_actions:
        action = "MASK"

    sanitized_text = case.text
    mask_map = {}
    if not monitor and action == "BLOCK":
        sanitized_text = ""
    elif not monitor and action == "MASK":
        numbered = Counter()
        pieces = []
        cursor = 0
        for start, end, kind, _ in spans:
            numbered[kind] += 1
            placeholder = f"[{kind}_{numbered[kind]}]"
            pieces.extend((case.text[cursor:start], placeholder))
            mask_map[placeholder] = case.text[start:end]
            cursor = end
        pieces.append(case.text[cursor:])
        sanitized_text = "".join(pieces)

    request = Request(
        f"{base_url}/v1/guard/input",
        data=json.dumps({"text": case.text, "profile": profile}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=5) as response:
        body = json.load(response)
        actual = {
            "status": response.status,
            "action": body["action"],
            "detections": [
                {key: detection[key] for key in ("type", "action", "span")}
                for detection in body["detections"]
            ],
            "sanitized_text": body["sanitized_text"],
            "mask_map": body["mask_map"],
        }

    expected = {
        "status": 200,
        "action": action,
        "detections": detections,
        "sanitized_text": sanitized_text,
        "mask_map": mask_map,
    }
    if actual != expected:
        raise AssertionError(f"{profile} / {case.name}\nExpected {expected!r}\nReceived {actual!r}")


def run_container(cases: tuple[Case, ...], domains_set: bool) -> None:
    name = f"veri-docker-smoke-{uuid.uuid4().hex[:12]}"
    domain_env = ["--env", f"VERI_INTERNAL_DOMAINS={DOMAIN}"] if domains_set else []
    docker(
        "run", "--detach", "--rm", "--name", name, "--publish", "127.0.0.1::8000",
        *domain_env, IMAGE, capture=True,
    )
    try:
        environment = json.loads(docker("inspect", "--format", "{{json .Config.Env}}", name, capture=True))
        configured_domains = [value for value in environment if value.startswith("VERI_INTERNAL_DOMAINS=")]
        if configured_domains != domain_env[1:]:
            raise AssertionError("Unexpected VERI_INTERNAL_DOMAINS in the Docker container")

        base_url = "http://" + docker("port", name, "8000/tcp", capture=True)
        wait_for_health(base_url)
        setting = DOMAIN if domains_set else "unset"
        for profile in ("strict_pdpa", "monitor"):
            for case in cases:
                check_case(base_url, case, profile, domains_set)
            print(f"PASS  domains={setting}  profile={profile}  {len(cases)} requests", flush=True)
    except Exception:
        subprocess.run(["docker", "logs", name], cwd=ROOT, check=False)
        raise
    finally:
        docker("stop", name, capture=True)


def main() -> None:
    review_cases = load_cases(FIXTURES / "cybersecurity_monitor_review.json")
    pilot_cases = load_cases(FIXTURES / "cybersecurity_docker_pilot.json")
    cases = (*CASES, *review_cases, *pilot_cases)
    docker("build", "--target", "guard", "--tag", IMAGE, ".")
    for domains_set in (True, False):
        run_container(cases, domains_set)
    print(f"PASS  {4 * len(cases)} guard requests, including {4 * len(pilot_cases)} from the pilot fixture")


if __name__ == "__main__":
    main()
