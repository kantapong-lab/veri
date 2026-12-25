# VERI AI gateway

Set `VERI_AI_UPSTREAM_URL` to enable `POST /v1/chat/completions`. The value is the full upstream endpoint URL, including the path. For example, set it to `https://ai.example.org/v1/chat/completions` for a company-approved provider and point the AI client's base URL at `http://127.0.0.1:8000/v1` for a local trial. With a `/chat/completions` upstream path, VERI also enables `POST /v1/files` and forwards uploads to the sibling `/files` endpoint on the same upstream.

```powershell
docker build --target guard -t veri:local .
docker run --rm -p 127.0.0.1:8000:8000 -e VERI_AI_UPSTREAM_URL=https://ai.example.org/v1/chat/completions -e VERI_INTERNAL_DOMAINS=corp.example veri:local
```

The gateway accepts non-streaming JSON requests with `model`, `messages`, and optional `stream: false`, `temperature`, `top_p`, `max_tokens`, and `max_completion_tokens`. Message content can be a string or a list of `{ "type": "text", "text": "..." }` blocks. Roles are `system`, `developer`, `user`, and `assistant`. Each message may also provide a `name`. Image inputs, tools, streaming, and unknown fields return a validation error.

VERI scans the message text in `monitor` mode before forwarding the request. The configured request body and text length limits apply. The upstream receives the original message content and the client's `Authorization` header. The gateway returns the upstream JSON body and status. The `X-Request-ID` response header identifies the audit event, whose `source` is `ai_gateway`. Audit events include detection counts and the action that `strict_pdpa` would take. The gateway forwards valid scanned prompts even when that action is `BLOCK`.

## Upload a file

Send a multipart `POST /v1/files` with one `file` part and one `purpose` field. The upload route accepts any file extension and sends the original file bytes, filename, purpose, and `Authorization` header to the approved provider. The provider still decides which uploads it supports.

```powershell
curl.exe http://127.0.0.1:8000/v1/files `
  -H "Authorization: Bearer $env:AI_API_KEY" `
  -F "purpose=user_data" `
  -F "file=@workers.csv"
```

Uploads return `X-VERI-Scan-Status`. The audit event also records `scan_status` and `file_bytes` under `source: ai_gateway_upload`.

| Status | What VERI inspected |
|---|---|
| `scanned` | The complete plain-text content. Supports UTF-8 and UTF-16 or UTF-32 with a byte order mark. |
| `partial` | The first `VERI_MAX_TEXT_CHARS` decoded characters. The audit action applies to that prefix. |
| `unscanned` | VERI found no supported plain-text representation. Examples include PDFs, Office files, images, and archives. The audit action is `null`. |

The gateway forwards valid uploads in all three states, including when the strict action for inspected text would be `BLOCK`. `VERI_AI_MAX_UPLOAD_BYTES` defaults to 16 MiB for the entire multipart request. Larger uploads return HTTP 413. `VERI_MAX_TEXT_CHARS` defaults to 10,000. Chat messages continue to use string or text-block content.

## Deployment and verification

Use the company authentication and rate-limiting gateway in front of VERI for deployment. Route the AI clients you want to cover through the VERI base URL. The upstream endpoint is set at startup. Upstream redirects, timeouts, and invalid or oversized responses return gateway errors.

Verify the flow locally with `python scripts/smoke_docker_ai_gateway.py`. One Docker run checks chat, text uploads, partial scans, binary forwarding, and the upload limit against a local mock provider.
