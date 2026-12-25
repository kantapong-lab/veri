# VERI AI gateway

Set `VERI_AI_UPSTREAM_URL` to enable `POST /v1/chat/completions`. The value is the full upstream endpoint URL, including the path. For example, set it to `https://ai.example.org/v1/chat/completions` for a company-approved provider and point the AI client's base URL at `http://127.0.0.1:8000/v1` for a local trial.

```powershell
docker build --target guard -t veri:local .
docker run --rm -p 127.0.0.1:8000:8000 -e VERI_AI_UPSTREAM_URL=https://ai.example.org/v1/chat/completions -e VERI_INTERNAL_DOMAINS=corp.example veri:local
```

The gateway accepts non-streaming JSON requests with `model`, `messages`, and optional `stream: false`, `temperature`, `top_p`, `max_tokens`, and `max_completion_tokens`. Message content can be a string or a list of `{ "type": "text", "text": "..." }` blocks. Roles are `system`, `developer`, `user`, and `assistant`. Each message may also provide a `name`. Image inputs, tools, streaming, and unknown fields return a validation error.

VERI scans the message text in `monitor` mode before forwarding the request. The configured request body and text length limits apply. The upstream receives the original message content and the client's `Authorization` header. The gateway returns the upstream JSON body and status. The `X-Request-ID` response header identifies the audit event, whose `source` is `ai_gateway`. Audit events include detection counts and the action that `strict_pdpa` would take. The gateway forwards valid scanned prompts even when that action is `BLOCK`.

Use the company authentication and rate-limiting gateway in front of VERI for deployment. Route the AI clients you want to cover through the VERI base URL. The upstream endpoint is set at startup. Upstream redirects, timeouts, and invalid or oversized responses return gateway errors.

Verify the flow locally with `python scripts/smoke_docker_ai_gateway.py`. The test uses synthetic text and a mock provider inside Docker.
