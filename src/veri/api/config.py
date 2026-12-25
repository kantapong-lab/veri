"""Environment configuration, read once at startup."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(value: str) -> bool:
    return value.strip().lower() not in ("0", "false", "no", "off", "")


@dataclass(frozen=True)
class Config:
    max_text_chars: int = 10_000
    max_body_bytes: int = 262_144
    audit_log_path: str = "audit/audit.jsonl"
    privacy_mode: bool = True
    person_name_model_dir: str | None = None
    internal_domains: tuple[str, ...] = ()
    ai_upstream_url: str | None = None
    ai_max_upload_bytes: int = 16 * 1024 * 1024
    outbound_gateway_token: str | None = None

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> "Config":
        e = os.environ if env is None else env
        d = cls()
        return cls(
            max_text_chars=int(e.get("VERI_MAX_TEXT_CHARS", d.max_text_chars)),
            max_body_bytes=int(e.get("VERI_MAX_BODY_BYTES", d.max_body_bytes)),
            audit_log_path=e.get("VERI_AUDIT_LOG_PATH", d.audit_log_path),
            privacy_mode=_bool(e.get("VERI_PRIVACY_MODE", "true")),
            person_name_model_dir=e.get("VERI_PERSON_NAME_MODEL_DIR") or None,
            internal_domains=tuple(
                domain for domain in e.get("VERI_INTERNAL_DOMAINS", "").split(",") if domain.strip()
            ),
            ai_upstream_url=e.get("VERI_AI_UPSTREAM_URL") or None,
            ai_max_upload_bytes=int(e.get("VERI_AI_MAX_UPLOAD_BYTES", d.ai_max_upload_bytes)),
            outbound_gateway_token=e.get("VERI_OUTBOUND_GATEWAY_TOKEN") or None,
        )
