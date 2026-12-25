"""Forward chat prompts and supported file uploads after a VERI monitor scan."""
from __future__ import annotations

import json
import re
from collections.abc import Iterable
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from itertools import chain
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from starlette.formparsers import MultiPartException, MultiPartParser

from veri.guard.profiles import Profile

from .body import BodyTooLarge, bounded_body
from .routes import error_response, scan_request
from .upload_text import read_text_prefix

_UPSTREAM_TIMEOUT_SECONDS = 30
_MAX_RESPONSE_BYTES = 2 * 1024 * 1024
_PURPOSE = re.compile(r"[a-z][a-z0-9_-]{0,31}")
_INVALID_FILENAME = re.compile(r'[\x00-\x1f\x7f/\\"]')
_MEDIA_TYPE = re.compile(r"[a-z0-9!#$%&'*+.^_`~-]+/[a-z0-9!#$%&'*+.^_`~-]+", re.IGNORECASE)
_UPLOAD_SOURCE = "ai_gateway_upload"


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

    query = f"?{upstream.query}" if upstream.query else ""
    chat_path = upstream.path + query
    base_path = upstream.path.rstrip("/")
    connect = HTTPSConnection if upstream.scheme == "https" else HTTPConnection
    router = APIRouter()

    def forward(
        request: Request, path: str, payload: bytes | Iterable[bytes], content_type: str,
        *, content_length: int | None = None,
    ) -> Response:
        request_id = request.state.request_id
        headers = {"Content-Type": content_type, "Accept": "application/json"}
        if content_length is not None:
            headers["Content-Length"] = str(content_length)
        authorization = request.headers.get("authorization")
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
        try:
            async for chunk in bounded_body(request, request.app.state.config.max_body_bytes):
                raw.extend(chunk)
        except BodyTooLarge:
            return error_response(413, "payload_too_large", "Request body too large", request_id)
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
        return await run_in_threadpool(forward, request, chat_path, payload, "application/json")

    async def upload_file(request: Request) -> Response:
        request_id = request.state.request_id
        config = request.app.state.config
        content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        if content_type != "multipart/form-data":
            return error_response(415, "unsupported_media_type", "Expected multipart/form-data", request_id)
        try:
            form = await MultiPartParser(
                request.headers, bounded_body(request, config.ai_max_upload_bytes),
                max_files=1, max_fields=1, max_part_size=64,
            ).parse()
        except BodyTooLarge:
            return error_response(413, "payload_too_large", "Request body too large", request_id)
        except MultiPartException:
            return error_response(422, "invalid_file_upload", "Expected one file and its purpose", request_id)

        try:
            file = form.get("file")
            purpose = form.get("purpose")
            if (
                not isinstance(file, UploadFile) or not file.filename or file.size is None
                or _INVALID_FILENAME.search(file.filename) or not isinstance(purpose, str)
                or not _PURPOSE.fullmatch(purpose)
            ):
                return error_response(422, "invalid_file_upload", "Expected one file and a valid purpose", request_id)
            text, status = await run_in_threadpool(read_text_prefix, file.file, config.max_text_chars)
            if text is None:
                await run_in_threadpool(
                    request.app.state.audit.record, request_id, Profile.MONITOR.value, None, 0, 0.0,
                    source=_UPLOAD_SOURCE, scan_status=status, file_bytes=file.size,
                )
            else:
                result = await run_in_threadpool(
                    scan_request, text, Profile.MONITOR, request,
                    source=_UPLOAD_SOURCE, scan_status=status, file_bytes=file.size,
                )
                if isinstance(result, JSONResponse):
                    return result

            # Rebuild the form with exactly the fields and file bytes that were accepted.
            mime_type = (file.content_type or "").partition(";")[0].strip()
            if not _MEDIA_TYPE.fullmatch(mime_type):
                mime_type = "application/octet-stream"
            boundary = uuid4().hex
            prefix = (
                f'--{boundary}\r\nContent-Disposition: form-data; name="purpose"\r\n\r\n{purpose}\r\n'
                f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{file.filename}"\r\n'
                f'Content-Type: {mime_type}\r\n\r\n'
            ).encode("utf-8")
            suffix = f"\r\n--{boundary}--\r\n".encode("ascii")
            payload = chain((prefix,), iter(lambda: file.file.read(64 * 1024), b""), (suffix,))
            files_path = base_path.removesuffix("/chat/completions") + "/files" + query
            response = await run_in_threadpool(
                forward, request, files_path, payload, f"multipart/form-data; boundary={boundary}",
                content_length=len(prefix) + file.size + len(suffix),
            )
            response.headers["X-VERI-Scan-Status"] = status
            return response
        finally:
            await form.close()

    if base_path.endswith("/chat/completions"):
        router.add_api_route("/v1/files", upload_file, methods=["POST"])

    return router
