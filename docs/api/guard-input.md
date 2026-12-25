# API: POST /v1/guard/input and GET /healthz

The API screens one prompt for Thai PII, secrets, and configured internal hostnames and URLs. Put an authenticating, rate-limiting gateway in front of the API before deployment (ADR 0002).

Sources: `.team/veri-phase1/contract/endpoints/guard-input.md`, `.team/veri-phase1/contract/endpoints/healthz.md`, `src/veri/api/routes.py`, `src/veri/api/schemas.py`, `src/veri/api/app.py`, `src/veri/api/audit.py`.

## POST /v1/guard/input

### Request

`Content-Type: application/json`

| Field | Type | Rule |
|---|---|---|
| `text` | string | required; may be empty; at most `VERI_MAX_TEXT_CHARS` (default 10000) |
| `profile` | string | optional: `strict_pdpa` (default) or `monitor`; any other value is 422 |

Unknown extra fields are rejected with 422.

```bash
curl -s -X POST http://localhost:8000/v1/guard/input \
  -H "Content-Type: application/json" \
  -d '{"text":"ID is 1-0010-00012-34-2","profile":"strict_pdpa"}'
```

### Response 200

```json
{"request_id":"9c1e5a...","action":"MASK","latency_ms":1.37,
 "detections":[{"type":"THAI_ID","confidence":0.99,"span":{"start":6,"end":23},"action":"MASK"}],
 "sanitized_text":"ID is [THAI_ID_1]","mask_map":{"[THAI_ID_1]":"1-0010-00012-34-2"}}
```

| Field | Type | Meaning |
|---|---|---|
| `request_id` | string | UUID4 hex; also in the `X-Request-ID` header and the audit line |
| `action` | `ALLOW`, `LOG_ONLY`, `MASK`, `BLOCK` | Most severe action under `strict_pdpa`. Monitor-only findings leave it unchanged. |
| `latency_ms` | number | handler time, 3 decimals |
| `detections` | array | sorted by `span.start`, no overlaps |
| `detections[].type` | string | `THAI_ID`, `PHONE`, `EMAIL`, `CREDIT_CARD`, `BANK_ACCOUNT`, `SECRET`, `PERSON_NAME`, `INTERNAL_HOST`, `PRIVATE_IP`, `FIREWALL_POLICY` or `SECURITY_FINDING` |
| `detections[].confidence` | number | fixed per type |
| `detections[].span` | object | `{start, end}` in Unicode code points of the original `text`; end exclusive. UTF-16 clients must convert |
| `detections[].action` | string | per-detection action from the profile table |
| `sanitized_text` | string | see table below; never null |
| `mask_map` | object | placeholder to original value; empty unless `action` is `MASK` |

| Case | `sanitized_text` | `mask_map` |
|---|---|---|
| `ALLOW` | input unchanged | `{}` |
| `monitor`, any detection | input unchanged | `{}` |
| `strict_pdpa`, `MASK` | each detection replaced by its placeholder | `{placeholder: original}` for each |
| `strict_pdpa`, `BLOCK` | `""` (blocked content is never forwarded) | `{}` |

### Profiles

| Type | `strict_pdpa` | `monitor` |
|---|---|---|
| `THAI_ID`, `PHONE`, `EMAIL`, `BANK_ACCOUNT`, `PERSON_NAME`, `INTERNAL_HOST`, `PRIVATE_IP` | MASK | LOG_ONLY |
| `CREDIT_CARD`, `SECRET` | BLOCK | LOG_ONLY |
| `FIREWALL_POLICY`, `SECURITY_FINDING` | ALLOW | LOG_ONLY |

Under `monitor` the text is never changed, and the top-level `action` is what `strict_pdpa` would return.

### Cybersecurity detection

- `SECRET` covers pasted Basic or Bearer `Authorization` and `Proxy-Authorization` values, `Cookie` values, the first cookie value in `Set-Cookie`, and common password, API-key, client-secret, and token assignments. Assignments support `=` and `:` with quoted or unquoted scalar values, indented YAML block scalars, and adjacent Kubernetes `env` list fields `name` and `value`. The contextual detector skips empty values, placeholders such as `[REDACTED]`, simple environment-variable references such as `${API_KEY}`, `pagination.token` fields, and `theme` cookies with the values `dark`, `light`, `system`, or `auto`.
- `VERI_INTERNAL_DOMAINS` is read at startup. Entries are comma-separated ASCII DNS names, including punycode when needed. Matching is case-insensitive and uses whole DNS labels. For `corp.example`, `db.corp.example` matches and `corp.example.public.example` does not. An empty list disables the detector. Invalid entries fail startup.
- `INTERNAL_HOST` covers standalone names, hostnames in SCP-style remotes, and URLs whose host matches the list. A URL match includes its path, query and fragment. If the same span contains a detected secret, the block action wins.
- `PRIVATE_IP` covers IPv4 literals and CIDRs within the RFC 1918 private ranges, IPv6 unique-local literals and CIDRs within `fc00::/7`, and IPv4-mapped forms of the private IPv4 ranges. An address inside a URL is masked by its literal span. This detector runs even when `VERI_INTERNAL_DOMAINS` is unset.
- `FIREWALL_POLICY` is emitted only in `monitor`. It reports the action in a named rule export with source or destination scope, or the rule action in a change ticket with traffic or zone context. Supported exports are JSON objects and single-line key-value rules. Ordinary deny logs can still produce existing findings such as `PRIVATE_IP`.
- `SECURITY_FINDING` is emitted only in `monitor`. It reports finding titles in scanner records with a labeled internal asset, and common security issue phrases tied to an internal asset in a scanner report or security ticket. Asset matching uses the existing `INTERNAL_HOST` and `PRIVATE_IP` detectors. Public advisories and standalone CVE references pass the finding rule.

### Placeholders

`[TYPE_n]`, for example `[THAI_ID_1]`, `[PHONE_2]`. `n` counts per type from 1 in order of appearance. Each span gets its own placeholder. If the input already contains a generated placeholder, that index is skipped. Restore: replace each placeholder in `sanitized_text` with its `mask_map` value to get the original input.

### Errors

One shape for every error:

```json
{"error":{"code":"validation_error","message":"Request validation failed","details":[{"loc":["body","text"],"msg":"Field required"}]},"request_id":"..."}
```

The request body is never echoed in errors, and no stack traces are returned.

| Status | `error.code` | When |
|---|---|---|
| 422 | `validation_error` | missing `text`, wrong type, unknown `profile`, unknown field, invalid JSON |
| 413 | `payload_too_large` | `text` longer than `VERI_MAX_TEXT_CHARS`, or declared `Content-Length` over `VERI_MAX_BODY_BYTES` (default 262144) |
| 405, 404 | (FastAPI default, wrapped in the same shape) | wrong method, unknown route |
| 500 | `internal_error` | unexpected failure; generic message |

### Latency

Target: p95 under 25 ms for about 2,000 characters on CPU in Docker, including routing, validation and the audit write. Phase 1 user measurement (Docker): p95 20.79 ms over 300 runs.

## GET /healthz

- No body, no parameters, no auth, not audited.
- `200` `{"status":"ok"}`
- `503` `{"status":"unavailable"}` if the audit log directory cannot be created or written.

```bash
curl -s http://localhost:8000/healthz
```

## Audit log

One JSON line per 200 response, appended to `VERI_AUDIT_LOG_PATH`. Fields include `ts`, `request_id`, `profile`, `action`, `types`, `counts`, `text_len`, `latency_ms`, `privacy_mode`. With Privacy Mode on (default) no raw text, matched values or `mask_map` are written. An audit write failure does not fail the request.

## Thai person names in CPU Docker

The `person-name` Docker target enables the frozen OpenVINO INT8 Thai name detector. It loads and verifies the model and tokenizer at startup. `strict_pdpa` masks a detected name as `[PERSON_NAME_1]`. `monitor` reports the span with `LOG_ONLY`, preserves the input text, and returns the action that the strict profile would take. Existing detection types retain priority in overlapping spans.

From the repository root, export the tokenizer with the same Python environment as the frozen benchmark, then build the name-enabled image.

```powershell
$env:PYTHONPATH = '.venv/thai-teacher-openvino-deps;.venv/thai-teacher-deps;.venv/thai-student-onnx-export;.venv/thai-ner-onnx-deps;src;scripts'
.venv/Scripts/python.exe scripts/prepare_person_name_runtime.py
docker build --target person-name --build-context person_name_model=.venv/person-name-model -t veri:person-name-int8-local .
docker run --rm -p 127.0.0.1:8000:8000 veri:person-name-int8-local
```

The default Docker target runs the original regex guard. The model-enabled target packages the OpenVINO graph, weights, and tokenizer from the named build context.
