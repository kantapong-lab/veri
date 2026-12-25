"""Forward text-only chat requests to a configured upstream after a VERI monitor scan."""
from __future__ import annotations

import json
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool

from veri.guard.profiles import Profile

from .routes import error_response, scan_request

_UPSTREAM_TIMEOUT_SECONDS = 30
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024


class TextPart(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    type: Literal["text"]
    text: str


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    role: Literal["system", "developer", "user", "assistant"]
    content: str | list[TextPart]
    name: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9_-]{1,64}$")


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    model: str = Field(min_length=1, max_length=200)
    messages: list[ChatMessage] = Field(min_length=1)
    stream: Literal[False] = False
    temperature: float | None = Field(default=None, ge=0, le=2)
    top_p: float | None = Field(default=None, ge=0, le=1)
    max_tokens: int | None = Field(default=None, gt=0)
    max_completion_tokens: int | None = Field(default=None, gt=0)


def create_gateway_router(upstream_url: str) -> APIRouter:
    try:
        upstream = urlsplit(upstream_url)
        host, port = upstream.hostname, upstream.port
    except ValueError:
        raise ValueError("VERI_AI_UPSTREAM_URL must be an HTTP(S) endpoint URL") from None
    if (
        upstream.scheme not in {"http", "https"} or not host or not upstream.path
        or upstream.username is not None or upstream.fragment
    ):
        raise ValueError("VERI_AI_UPSTREAM_URL must be an HTTP(S) endpoint URL without credentials or a fragment")

    path = upstream.path + (f"?{upstream.query}" if upstream.query else "")
    connect = HTTPSConnection if upstream.scheme == "https" else HTTPConnection
    router = APIRouter()

    def forward(request_id: str, authorization: str | None, payload: bytes) -> Response:
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if authorization:
            headers["Authorization"] = authorization

        connection = connect(host, port, timeout=_UPSTREAM_TIMEOUT_SECONDS)
        try:
            connection.request("POST", path, body=payload, headers=headers)
            with connection.getresponse() as upstream_response:
                content_type = upstream_response.getheader("Content-Type", "").partition(";")[0].strip().lower()
                encoding = upstream_response.getheader("Content-Encoding", "identity").strip().lower()
                if 300 <= upstream_response.status < 400 or content_type != "application/json" or encoding != "identity":
                    return error_response(502, "upstream_response", "Expected a JSON response from the AI upstream", request_id)
                body = upstream_response.read(_MAX_RESPONSE_BYTES + 1)
                if len(body) > _MAX_RESPONSE_BYTES:
                    return error_response(502, "upstream_response", "AI upstream response exceeds the size limit", request_id)
                try:
                    json.loads(body)
                except (ValueError, RecursionError):
                    return error_response(502, "upstream_response", "AI upstream returned invalid JSON", request_id)
                return Response(body, status_code=upstream_response.status, media_type="application/json")
        except TimeoutError:
            return error_response(504, "upstream_timeout", "AI upstream timed out", request_id)
        except (HTTPException, OSError, ValueError):
            return error_response(502, "upstream_unavailable", "AI upstream request failed", request_id)
        finally:
            connection.close()

    @router.post("/v1/chat/completions")
    async def chat_completions(request: Request) -> Response:
        request_id = request.state.request_id
        content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        if content_type != "application/json":
            return error_response(415, "unsupported_media_type", "Expected application/json", request_id)

        raw = bytearray()
        limit = request.app.state.config.max_body_bytes
        async for chunk in request.stream():
            if len(raw) + len(chunk) > limit:
                return error_response(413, "payload_too_large", "Request body too large", request_id)
            raw.extend(chunk)
        try:
            chat = ChatRequest.model_validate_json(raw)
        except ValidationError:
            return error_response(422, "invalid_chat_request", "Expected a supported text-only chat request", request_id)

        # Keep text parts within a message together, but separate distinct messages.
        text = "\n\n".join(
            message.content if isinstance(message.content, str) else "".join(part.text for part in message.content)
            for message in chat.messages
        )
        result = await run_in_threadpool(scan_request, text, Profile.MONITOR, request, source="ai_gateway")
        if isinstance(result, JSONResponse):
            return result

        payload = chat.model_dump_json(exclude_unset=True).encode("utf-8")
        return await run_in_threadpool(forward, request_id, request.headers.get("authorization"), payload)

    return router
