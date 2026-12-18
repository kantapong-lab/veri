"""HTTP routes: validate, call veri.guard, shape the response."""
from __future__ import annotations

import time

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from veri.guard import guard

from .schemas import DetectionOut, GuardRequest, GuardResponse, Span

router = APIRouter()


def error_response(
    status: int,
    code: str,
    message: str,
    request_id: str,
    details: list[dict] | None = None,
) -> JSONResponse:
    err: dict[str, object] = {"code": code, "message": message}
    if details is not None:
        err["details"] = details
    return JSONResponse(
        {"error": err, "request_id": request_id},
        status_code=status,
        headers={"X-Request-ID": request_id},
    )


@router.post("/v1/guard/input", response_model=GuardResponse)
def guard_input(body: GuardRequest, request: Request):
    started = time.perf_counter()
    request_id: str = request.state.request_id
    config = request.app.state.config
    if len(body.text) > config.max_text_chars:
        return error_response(
            413, "payload_too_large", "Text exceeds the size limit", request_id
        )
    person_names = request.app.state.person_names
    if person_names is None and config.person_name_model_dir is not None:
        return error_response(503, "model_unavailable", "Person-name model unavailable", request_id)
    if person_names is None:
        result = guard(body.text, body.profile)
    else:
        result = guard(body.text, body.profile, person_names=person_names)
    detections = [
        DetectionOut(
            type=g.detection.type.value,
            confidence=g.detection.confidence,
            span=Span(start=g.detection.start, end=g.detection.end),
            action=g.action,
        )
        for g in result.detections
    ]
    latency_ms = round((time.perf_counter() - started) * 1000, 3)
    response = GuardResponse(
        request_id=request_id,
        action=result.action,
        latency_ms=latency_ms,
        detections=detections,
        sanitized_text=result.sanitized_text,
        mask_map=result.mask_map,
    )
    request.app.state.audit.record(
        request_id, body.profile.value, result, len(body.text), latency_ms
    )
    return response


@router.get("/healthz")
def healthz(request: Request):
    if request.app.state.audit.writable():
        return {"status": "ok"}
    return JSONResponse({"status": "unavailable"}, status_code=503)
