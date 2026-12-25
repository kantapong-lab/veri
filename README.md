# VERI

VERI is a CPU privacy guard API for screening text before it is sent to another service. Its regex detectors cover Thai national IDs, phone numbers, email addresses, credit cards, bank accounts, and secrets. An optional fine-tuned Thai name model detects the exact text span of each person name and runs locally with OpenVINO INT8. VERI processes the submitted text directly, without document retrieval or RAG.

## Run locally

With Docker running, build and start the default guard from the repository root.

```powershell
docker build -t veri:local .
docker run --rm -p 127.0.0.1:8000:8000 veri:local
```

In a second PowerShell terminal, check health and send a synthetic request.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/healthz

$body = @{
    text = 'Contact desk@example.com'
    profile = 'strict_pdpa'
} | ConvertTo-Json

Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/v1/guard/input -ContentType 'application/json' -Body $body
```

The request returns `MASK` and `Contact [EMAIL_1]`. In `strict_pdpa` mode, VERI masks supported personal data and blocks detected cards and secrets. In `monitor` mode, VERI preserves the original text and marks detections as `LOG_ONLY`. The top-level action still shows what the strict profile would do. Masking responses include a `mask_map` with the original matched values. [API reference](docs/api/guard-input.md)

## Screen credentials and private infrastructure

VERI detects credentials in pasted Basic and Bearer authorization headers, cookie headers, and config fields such as `DB_PASSWORD`, `API_KEY`, and `refresh_token`. These are reported as `SECRET` and blocked by `strict_pdpa`.

Set `VERI_INTERNAL_DOMAINS` to a comma-separated list of internal DNS names at startup. For example, add `-e VERI_INTERNAL_DOMAINS=corp.example,svc.cluster.local` to `docker run`. Each entry matches the configured name and its subdomains. With this setting, `https://db.corp.example:8443/admin` becomes `[INTERNAL_HOST_1]` under `strict_pdpa`. Internal host masking is disabled by default.

VERI masks private IPv4 and unique-local IPv6 addresses and CIDR ranges as `PRIVATE_IP` under `strict_pdpa`. Private IP detection runs independently of the internal domain list.

Forward `sanitized_text` to downstream services and keep the reversible `mask_map` with the trusted caller.

## Route company AI prompts through VERI

Open the [VERI feature walkthrough](docs/veri-feature-walkthrough.html) in a browser to explore the guard and gateway flows and compare both profiles on synthetic examples.

Set `VERI_AI_UPSTREAM_URL` to the full Chat Completions endpoint of your approved AI provider, for example `https://ai.example.org/v1/chat/completions`. Point your company AI client at VERI's `/v1` base URL. The opt-in `/v1/chat/completions` route scans text messages in `monitor`, writes the existing metadata-only audit event, then forwards the original message content and the client's `Authorization` header to the configured provider. The audit action is the decision `strict_pdpa` would make. The provider still receives the original prompt.

This gateway supports buffered, text-only Chat Completions with string messages or text content blocks. It returns a validation error for streaming, tools, images, and other unsupported request fields. Put the service behind your company authentication and rate-limiting gateway before deploying it. [Gateway API and setup](docs/api/ai-gateway.md)

Send files of any extension through `POST /v1/files`, subject to the configured upload size and provider support. VERI scans plain text in `monitor`, forwards the original file bytes, and reports whether the upload was scanned, partially scanned, or unscanned.

Run one Docker test with a local mock provider:

```powershell
python scripts/smoke_docker_ai_gateway.py
```

## Monitor traffic on a managed internet gateway

The outbound gateway connector lets NGINX mirror readable HTTP requests on approved routes to VERI in `monitor`. Clients continue using the managed gateway. VERI records detection metadata while the gateway forwards the original request to its destination. [Network architecture walkthrough](docs/veri-network-architecture.html) · [Connector setup and Docker verification](docs/api/outbound-gateway.md)

## Enable Thai person-name detection

Download the frozen [v1.0.0 model bundle](https://github.com/kantapong-lab/veri/releases/tag/v1.0.0) and follow the [checksum and Docker build instructions](docs/plan/thai-name-int8-release.md#clean-cpu-docker-verification) for the `person-name` target. That image adds `PERSON_NAME` detections. The default Docker image runs the regex detectors.

The frozen model achieved **91.03% exact-span F1** and **91.67% recall** on 96 approved blind rows, with **3 false alarms among 48 hard negatives**. The CPU Docker benchmark exceeded the original **<25 ms** p95 target. The measured latency and accepted exception are recorded in the [release notes](docs/plan/thai-name-int8-release.md#accepted-p95-exception).

## Run tests

With Docker running, run the cybersecurity smoke test from the repository root:

```powershell
python scripts/smoke_docker_guard.py
```

The script builds the guard image once and runs 172 requests. It covers synthetic credential, URL, and scanner prompts, 15 [config and support snippets](tests/fixtures/cybersecurity_monitor_review.json), and 14 [private IP, firewall, and incident pilot snippets](tests/fixtures/cybersecurity_docker_pilot.json). It runs both profiles with `VERI_INTERNAL_DOMAINS` set to `corp.example` and unset. It checks HTTP status, detection types and spans, actions, sanitized text, and mask maps, then removes the temporary containers.

With Python 3.11+ and `uv` installed, run the API, guard, and detector tests.

```powershell
uv sync --frozen
uv run pytest -q tests/api tests/guard tests/detectors
```
