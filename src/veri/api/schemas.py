"""Pydantic v2 request and response models."""
from __future__ import annotations

from pydantic import BaseModel, ConfigDict, StrictStr

from veri.guard.profiles import DEFAULT_PROFILE, Action, Profile


class GuardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: StrictStr
    profile: Profile = DEFAULT_PROFILE


class Span(BaseModel):
    start: int
    end: int


class DetectionOut(BaseModel):
    type: str
    confidence: float
    span: Span
    action: Action


class GuardResponse(BaseModel):
    request_id: str
    action: Action
    latency_ms: float
    detections: list[DetectionOut]
    sanitized_text: str
    mask_map: dict[str, str]
