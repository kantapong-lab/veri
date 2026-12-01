# POST /v1/guard/input

Screens one prompt. Synchronous `def` handler (runs in the threadpool); detection and masking are plain functions in `veri.guard`, the route only parses, calls and responds. No authentication (Phase 1).

## Request (`application/json`)
| Field | Type | Rule |
|---|---|---|
| `text` | string | required, strict string (a number or null is 422), may be empty, at most `VERI_MAX_TEXT_CHARS` |
| `profile` | string | optional, `monitor` or `strict_pdpa`; default `strict_pdpa` (fail closed, D-6, user-confirmed); any other value is 422 |

Unknown extra fields are 422 (`extra=forbid`).

## Response 200
```json
{"request_id":"9c1e5a...","action":"MASK","latency_ms":1.37,
 "detections":[{"type":"THAI_ID","confidence":0.99,"span":{"start":6,"end":23},"action":"MASK"}],
 "sanitized_text":"ID is [THAI_ID_1]","mask_map":{"[THAI_ID_1]":"1-0010-00012-34-2"}}
```
| Field | Type | Rule |
|---|---|---|
| `request_id` | string | UUID4 hex, also returned in the `X-Request-ID` header and the audit line |
| `action` | `ALLOW`, `LOG_ONLY`, `MASK`, `BLOCK` | most severe detection action; `BLOCK` over `MASK` over `LOG_ONLY` over `ALLOW`; no detections is `ALLOW`. Under `monitor` it is the action `strict_pdpa` would return (ADR 0001); `LOG_ONLY` as a top-level value does not occur in Phase 1 |
| `latency_ms` | number | handler time from entry to response build, 3 decimals |
| `detections` | array | sorted by `span.start`, no overlaps |
| `detections[].type` | string | a `DetectionType` |
| `detections[].confidence` | number | fixed per type, see [detectors](../detectors.md) |
| `detections[].span` | object | `{start,end}`, code points into the ORIGINAL `text`, end exclusive. UTF-16 clients must convert |
| `detections[].action` | string | per-detection action from the profile table. ADDITIVE to the user's shape (D-5, user-confirmed): without it "all detections are LOG_ONLY" (AC-13) is untestable |
| `sanitized_text` | string | see the table below; never null |
| `mask_map` | object | placeholder to original value; empty unless the action is `MASK` |

| Case | `sanitized_text` | `mask_map` |
|---|---|---|
| `ALLOW` | input unchanged | `{}` |
| `monitor`, any detection | input unchanged | `{}` |
| `strict_pdpa`, `MASK` | every detection replaced by its placeholder (all types masked, none is BLOCK) | `{placeholder: original}` for each |
| `strict_pdpa`, `BLOCK` | `""` (blocked content is never forwarded, D-4) | `{}` |

Profile tables (types from ADR 0001): `strict_pdpa` maps `THAI_ID`, `PHONE`, `EMAIL`, `BANK_ACCOUNT` to `MASK` and `CREDIT_CARD`, `SECRET` to `BLOCK`; `monitor` maps every type to `LOG_ONLY`. Under `strict_pdpa`, a `BLOCK` response still lists every detection, each with its own action. Detections are those left after the [overlap union](../detectors.md): matches merged into one span are not listed separately.

Placeholders: `[TYPE_n]` with the `DetectionType` name, for example `[THAI_ID_1]`, `[PHONE_2]`; `n` counts per type from 1 in order of appearance; each span gets its own placeholder (no deduplication, so restore is exact). If the input already contains a generated placeholder string, that index is skipped. Restore: replace each placeholder in `sanitized_text` with `mask_map[placeholder]` and the result equals the input.

## Errors (one shape for every error)
```json
{"error":{"code":"validation_error","message":"Request validation failed","details":[{"loc":["body","text"],"msg":"Field required"}]},"request_id":"..."}
```
- Never echoes the request body: the default FastAPI 422 body includes `input`, so BE installs a custom handler that keeps only `loc` and `msg`
- No stack traces, no internal ids

| Status | `error.code` | When | AC |
|---|---|---|---|
| 422 | `validation_error` | missing `text`, wrong type, unknown `profile`, unknown field, invalid JSON | AC-15 |
| 413 | `payload_too_large` | `len(text)` over `VERI_MAX_TEXT_CHARS`, or `Content-Length` over `VERI_MAX_BODY_BYTES` (checked before parsing; a chunked body with no length is not size-checked by the middleware, only by the text limit) | AC-15 |
| 500 | `internal_error` | unexpected failure; generic message | none |
| 405, 404 | FastAPI default shape wrapped into this error shape | wrong method, unknown route | none |

## Behaviour notes
- Latency budget (AC-20): p95 under 25 ms for 2,000 characters on CPU inside Docker, including routing, validation and the audit write
- The raw `text` and `mask_map` are never logged by the app (not in uvicorn logs, not in the audit line); response bodies are not logged
- Rate limits: none in Phase 1; the size limits are the only abuse control
