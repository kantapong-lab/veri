"""Build VERI and verify the cybersecurity guard over HTTP in Docker."""
from __future__ import annotations

import json
import subprocess
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
REVIEW_FIXTURE = ROOT / "tests" / "fixtures" / "cybersecurity_monitor_review.json"
IMAGE = "veri:docker-smoke"
DOMAIN = "corp.example"
INTERNAL_URL = "https://db.corp.example:8443/admin?view=status#summary"
INTERNAL_LINE = f"Check {INTERNAL_URL}"
THREE_URLS = (
    f"Internal: {INTERNAL_URL}\n"
    "Public: https://www.example.org/docs\n"
    "Lookalike: https://corp.example.public.example/docs"
)


@dataclass(frozen=True)
class Case:
    name: str
    text: str
    secret: str | None = None
    internal_url: str | None = None


CREDENTIALS = (
    Case("bearer", "Authorization: Bearer synthetic-smoke-token-47", "synthetic-smoke-token-47"),
    Case("basic", "Authorization: Basic c21va2U6c3ludGhldGljLTQ3", "c21va2U6c3ludGhldGljLTQ3"),
    Case("cookie", "Cookie: session_id=synthetic-session-47", "synthetic-session-47"),
    Case("config-password", 'DB_PASSWORD="synthetic sample 42!"', "synthetic sample 42!"),
    Case("api-key", "X-API-Key: synthetic-api-key-47", "synthetic-api-key-47"),
)
CASES = (
    *CREDENTIALS,
    *(
        Case(f"{case.name}+internal-url", f"{case.text}\n{INTERNAL_LINE}", case.secret, INTERNAL_URL)
        for case in CREDENTIALS
    ),
    Case("internal-url", INTERNAL_LINE, internal_url=INTERNAL_URL),
    Case("internal-public-lookalike", THREE_URLS, internal_url=INTERNAL_URL),
)


def load_review_cases() -> tuple[Case, ...]:
    fixture = json.loads(REVIEW_FIXTURE.read_text(encoding="utf-8"))
    if fixture["internal_domains"] != DOMAIN:
        raise ValueError(f"{REVIEW_FIXTURE.name} must use the smoke test domain {DOMAIN}")

    cases = []
    for row in fixture["cases"]:
        labels = {}
        for label in row["expected"]:
            kind = label["type"]
            value = label["value"]
            if kind not in {"SECRET", "INTERNAL_HOST"} or kind in labels:
                raise ValueError(f"{row['id']}: unsupported or repeated expected detection {kind}")
            if not value or row["text"].count(value) != 1:
                raise ValueError(f"{row['id']}: expected {kind} value must occur exactly once")
            labels[kind] = value
        cases.append(Case(row["id"], row["text"], labels.get("SECRET"), labels.get("INTERNAL_HOST")))
    return tuple(cases)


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
    internal_url = case.internal_url if domains_set else None
    detections = []
    for kind, value, action in (
        ("SECRET", case.secret, "BLOCK"),
        ("INTERNAL_HOST", internal_url, "MASK"),
    ):
        if value is not None:
            start = case.text.index(value)
            detections.append({
                "type": kind,
                "action": "LOG_ONLY" if monitor else action,
                "span": {"start": start, "end": start + len(value)},
            })
    detections.sort(key=lambda detection: detection["span"]["start"])

    action = "ALLOW"
    if case.secret is not None:
        action = "BLOCK"
    elif internal_url is not None:
        action = "MASK"

    sanitized_text = case.text
    mask_map = {}
    if not monitor and action == "BLOCK":
        sanitized_text = ""
    elif not monitor and internal_url is not None:
        placeholder = "[INTERNAL_HOST_1]"
        sanitized_text = case.text.replace(internal_url, placeholder, 1)
        mask_map[placeholder] = internal_url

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
    review_cases = load_review_cases()
    cases = (*CASES, *review_cases)
    docker("build", "--target", "guard", "--tag", IMAGE, ".")
    for domains_set in (True, False):
        run_container(cases, domains_set)
    print(f"PASS  {4 * len(cases)} guard requests, including {4 * len(review_cases)} from the review fixture")


if __name__ == "__main__":
    main()
