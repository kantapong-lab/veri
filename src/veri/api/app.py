"""App factory, error handlers, request-id and body-size middleware."""
from __future__ import annotations

import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from veri.detectors.internal_hosts import InternalHostDetector

from .ai_gateway import create_gateway_router
from .audit import AuditLog
from .config import Config
from .outbound_gateway import create_outbound_router
from .routes import error_response, router

_HTTP_CODES = {404: "not_found", 405: "method_not_allowed"}


class RequestContextMiddleware:
    """Sets request_id, adds X-Request-ID, rejects oversized declared bodies (413)."""

    def __init__(self, app, max_body_bytes: int, max_upload_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes
        self.max_upload_bytes = max_upload_bytes

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        limit = self.max_upload_bytes if scope["path"] == "/v1/files" else self.max_body_bytes

        for name, value in scope.get("headers", []):
            if name == b"content-length":
                try:
                    too_big = int(value) > limit
                except ValueError:
                    too_big = False
                if too_big:
                    resp = error_response(
                        413, "payload_too_large", "Request body too large", request_id
                    )
                    await resp(scope, receive, send)
                    return

        async def send_with_id(message):
            if message["type"] == "http.response.start":
                headers = [
                    (k, v) for k, v in message.get("headers", []) if k.lower() != b"x-request-id"
                ]
                headers.append((b"x-request-id", request_id.encode()))
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, send_with_id)


def create_app(config: Config | None = None) -> FastAPI:
    config = config or Config.from_env()
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if config.person_name_model_dir is not None:
            from veri.detectors.thai_person_name import ThaiPersonNameDetector

            app.state.person_names = ThaiPersonNameDetector(config.person_name_model_dir)
        yield

    app = FastAPI(
        title="VERI guard", version="0.1.0", docs_url=None, redoc_url=None, openapi_url=None,
        lifespan=lifespan,
    )
    app.state.person_names = None
    app.state.internal_hosts = InternalHostDetector(config.internal_domains)
    app.state.config = config
    app.state.audit = AuditLog(config.audit_log_path, config.privacy_mode)
    app.add_middleware(
        RequestContextMiddleware, max_body_bytes=config.max_body_bytes,
        max_upload_bytes=config.ai_max_upload_bytes if config.ai_upstream_url else config.max_body_bytes,
    )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError):
        details = [
            {"loc": list(e.get("loc", ())), "msg": str(e.get("msg", ""))} for e in exc.errors()
        ]
        return error_response(
            422,
            "validation_error",
            "Request validation failed",
            request.state.request_id,
            details,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException):
        code = _HTTP_CODES.get(exc.status_code, "http_error")
        resp = error_response(exc.status_code, code, "Request failed", request.state.request_id)
        for k, v in (exc.headers or {}).items():
            resp.headers[k] = v
        return resp

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception):
        return error_response(
            500,
            "internal_error",
            "Internal server error",
            getattr(request.state, "request_id", ""),
        )

    app.include_router(router)
    if config.ai_upstream_url is not None:
        app.include_router(create_gateway_router(config.ai_upstream_url))
    if config.outbound_gateway_token is not None:
        app.include_router(create_outbound_router(config.outbound_gateway_token))
    return app


app = create_app()
