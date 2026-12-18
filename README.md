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

## Enable Thai person-name detection

Download the frozen [v1.0.0 model bundle](https://github.com/kantapong-lab/veri/releases/tag/v1.0.0) and follow the [checksum and Docker build instructions](docs/plan/thai-name-int8-release.md#clean-cpu-docker-verification) for the `person-name` target. That image adds `PERSON_NAME` detections. The default Docker image runs the regex detectors.

The frozen model achieved **91.03% exact-span F1** and **91.67% recall** on 96 approved blind rows, with **3 false alarms among 48 hard negatives**. The CPU Docker benchmark exceeded the original **<25 ms** p95 target. The measured latency and accepted exception are recorded in the [release notes](docs/plan/thai-name-int8-release.md#accepted-p95-exception).

## Run tests

With Python 3.11+ and `uv` installed, run the API, guard, and detector tests.

```powershell
uv sync --frozen
uv run pytest -q tests/api tests/guard tests/detectors
```
