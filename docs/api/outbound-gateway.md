# Outbound internet gateway connector

The connector accepts authenticated copies of readable outbound HTTP requests. [The NGINX configuration](../../deploy/nginx/default.conf.template) mirrors requests on a managed route to VERI and sends the original request to a configured destination. The client uses the same gateway URL and receives the destination response. NGINX ignores the mirror response. [NGINX mirror behavior](https://nginx.org/en/docs/http/ngx_http_mirror_module.html)

## Connect a managed route

1. Set `VERI_OUTBOUND_GATEWAY_TOKEN` on VERI to a dedicated secret. This enables `POST /v1/gateway/outbound`.
2. Apply the mirror to an approved route at a gateway that already has access to readable HTTP. Keep the connector and VERI on a private network. Use the normal company authentication policy on the managed client route.
3. Configure NGINX with the same `VERI_OUTBOUND_GATEWAY_TOKEN`, set `VERI_OUTBOUND_SCAN_URL` to VERI’s full connector URL, and set `VERI_DESTINATION_URL` to the origin of the approved destination. The sample uses static destinations and verifies upstream certificates for HTTPS. With the official NGINX image, put `default.conf.template` in `/etc/nginx/templates` and set `NGINX_ENVSUBST_FILTER=^VERI_`.

```text
Client → Managed NGINX route ──────────→ Approved destination
                    └─ Readable copy → VERI monitor scan → Audit metadata
```

## What VERI receives

The mirror sends the original request target and a body copy to VERI. It supplies its own gateway token and forwards only the content type and encoding needed for the scan. The client’s authorization and cookie headers stay on the original route. VERI scans UTF-8 plain text, JSON, and URL-encoded form bodies and inspects the decoded request target. The connector returns HTTP 204 for an accepted copy. Invalid tokens return HTTP 401.

An audit event has `source: outbound_gateway`, `profile: monitor`, detection metadata, and a `scan_status`. `scanned` means the supplied readable text was fully inspected. `partial` means only part of the copied request was scanned, such as the request target accompanying an unsupported body or the first `VERI_MAX_TEXT_CHARS` characters. `unscanned` means the copy contained no readable input. The guard’s `VERI_MAX_BODY_BYTES` limit applies to each copy. An oversized copy returns HTTP 413 and NGINX still serves the original request.

This is a request-mirroring integration for configured routes. Coverage depends on traffic reaching those routes and on the gateway’s ability to read it. NGINX buffers mirrored request bodies before creating the mirror operation. Apply it where that fits the existing route. [NGINX request body buffering](https://nginx.org/en/docs/http/ngx_http_mirror_module.html#mirror_request_body)

## Verify locally

```powershell
python scripts/smoke_docker_outbound_gateway.py
```

The test submits one ordinary HTTP request to a temporary NGINX gateway using synthetic text. It verifies the mock destination received the original request and VERI recorded a monitor audit event with no raw matched values.
