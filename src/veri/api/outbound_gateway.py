"""Accept authenticated copies of readable requests from a managed gateway."""
from __future__ import annotations

import json
from secrets import compare_digest
from urllib.parse import parse_qsl, unquote

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from veri.guard.profiles import Profile

from .body import BodyTooLarge, bounded_body
from .routes import error_response, scan_request

_SOURCE = "outbound_gateway"
_TOKEN_HEADER = "x-veri-gateway-token"
_URI_HEADER = "x-veri-original-uri"


def _body_text(body: bytearray, media_type: str, encoding: str) -> str | None:
    if not body:
        return ""
    if encoding not in {"", "identity"}:
        return None
    is_json = media_type == "application/json" or media_type.endswith("+json")
    is_form = media_type == "application/x-www-form-urlencoded"
    if not (is_json or is_form or media_type.startswith("text/")):
        return None

    try:
        decoded = body.decode("utf-8-sig")
        if "\x00" in decoded:
            return None
        if is_form:
            fields = parse_qsl(decoded, keep_blank_values=True, max_num_fields=4096, errors="strict")
            return "\n".join(f"{key}: {value}" for key, value in fields)
        if is_json:
            # Decode string values so escaped line breaks in a prompt retain their original layout.
            pending = [(None, json.loads(decoded))]
            lines = []
            while pending:
                key, value = pending.pop()
                if isinstance(value, dict):
                    pending.extend(reversed(list(value.items())))
                elif isinstance(value, list):
                    pending.extend((key, child) for child in reversed(value))
                elif value is not None:
                    lines.append(f"{key}: {value}" if key is not None else str(value))
            return "\n".join(lines)
    except (ValueError, RecursionError):
        return None
    return decoded


def create_outbound_router(token: str) -> APIRouter:
    router = APIRouter()
    expected_token = token.encode("utf-8")

    @router.post("/v1/gateway/outbound")
    async def receive_outbound(request: Request) -> Response:
        request_id = request.state.request_id
        presented = request.headers.get(_TOKEN_HEADER, "").encode("utf-8")
        if not compare_digest(presented, expected_token):
            return error_response(401, "invalid_gateway_token", "Gateway authentication required", request_id)

        config = request.app.state.config
        raw = bytearray()
        try:
            async for chunk in bounded_body(request, config.max_body_bytes):
                raw.extend(chunk)
        except BodyTooLarge:
            return error_response(413, "payload_too_large", "Gateway copy exceeds the size limit", request_id)

        media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        encoding = request.headers.get("content-encoding", "").strip().lower()
        body = await run_in_threadpool(_body_text, raw, media_type, encoding)
        uri = unquote(request.headers.get(_URI_HEADER, ""))
        text = "\n\n".join(part for part in (uri, body) if part)
        status = "scanned"
        if not text:
            status = "unscanned"
            await run_in_threadpool(
                request.app.state.audit.record, request_id, Profile.MONITOR.value, None, 0, 0.0,
                source=_SOURCE, scan_status=status,
            )
        else:
            if body is None or len(text) > config.max_text_chars:
                status = "partial"
            result = await run_in_threadpool(
                scan_request, text[:config.max_text_chars], Profile.MONITOR, request,
                source=_SOURCE, scan_status=status,
            )
            if isinstance(result, JSONResponse):
                return result
        return Response(status_code=204, headers={"X-VERI-Scan-Status": status})

    return router
