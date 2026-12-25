"""Append-only JSONL audit log. Never writes text, mask_map or matched values."""
from __future__ import annotations

import json
import os
import sys
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from veri.guard import GuardResult


class AuditLog:
    def __init__(self, path: str, privacy_mode: bool = True) -> None:
        self._path = Path(path)
        self._privacy_mode = privacy_mode
        self._lock = threading.Lock()

    def writable(self) -> bool:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with open(self._path, "a", encoding="utf-8"):
                pass
            return os.access(self._path.parent, os.W_OK)
        except OSError:
            return False

    def record(
        self,
        request_id: str,
        profile: str,
        result: GuardResult,
        text_len: int,
        latency_ms: float,
        *,
        source: str | None = None,
    ) -> None:
        counts = Counter(g.detection.type.value for g in result.detections)
        now = datetime.now(timezone.utc)
        event: dict[str, object] = {
            "ts": now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z",
            "request_id": request_id,
            "profile": profile,
            "action": result.action.value,
            "types": sorted(counts),
            "counts": dict(sorted(counts.items())),
            "text_len": text_len,
            "latency_ms": latency_ms,
            "privacy_mode": self._privacy_mode,
        }
        if source is not None:
            event["source"] = source
        if not self._privacy_mode:
            event["spans"] = [
                {
                    "type": g.detection.type.value,
                    "start": g.detection.start,
                    "end": g.detection.end,
                }
                for g in result.detections
            ]
        line = json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n"
        try:
            with self._lock:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with open(self._path, "a", encoding="utf-8") as f:
                    f.write(line)
        except OSError as exc:
            print(f"audit write failed: {type(exc).__name__}", file=sys.stderr)
