"""CPU inference for the frozen Thai PERSON_NAME model."""
from __future__ import annotations

import os
import re
from hashlib import file_digest
from pathlib import Path
from threading import Lock

import numpy as np
import openvino as ov
from tokenizers import Tokenizer

from .types import Detection, DetectionType

_MODEL_FILES = {
    "teacher-int8.xml": "37d1bab5cbf338938e6d8c41d1285674ca3c066fefe60f5ed39e8528d534a2af",
    "teacher-int8.bin": "43bc3f53b1c2043d33ebd1d37c2db241588dcc73e67355807830e61eb56acbe8",
    "tokenizer.json": "3ea251a6f9de46ffefc765003d09fc8985f0a08d6ae07748b0e41383db843bae",
}
_THAI_LETTERS = re.compile(r"[ก-ฮ]")
_MAX_TOKENS = 510
_WINDOW_CHARS = 384
_OVERLAP_CHARS = 64
_BOUNDARY_WEIGHT = np.float32(0.35)

O, B, I, E, S = range(5)
_TRANSITIONS = np.full((5, 5), -np.inf)
for state, following in ((O, (O, B, S)), (B, (I, E)), (I, (I, E)), (E, (O, B, S)), (S, (O, B, S))):
    _TRANSITIONS[state, list(following)] = 0


def _encode(text: str, tokenizer: Tokenizer) -> dict[str, np.ndarray]:
    # These inputs mirror the teacher's tokenizer and character-offset mapping.
    parts, positions = [], []
    cursor = 0
    for char in text:
        positions.append(cursor)
        piece = "<_>" if char.isspace() else char
        parts.append(piece)
        cursor += len(piece)
    encoding = tokenizer.encode("".join(parts))
    owners = [0] * cursor
    for index, (start, end) in enumerate(encoding.offsets):
        owners[start:end] = [index] * (end - start)
    previous = 0
    for index, owner in enumerate(owners):
        if owner:
            previous = owner
        else:
            owners[index] = previous

    def batch(values):
        return np.asarray([values], dtype=np.int64)

    return {
        "ids": batch(encoding.ids),
        "attention": batch(encoding.attention_mask),
        "mapping": batch([owners[index] for index in positions]),
        "characters": batch([ord(char) % 512 + 1 for char in text]),
    }


def _decode(text: str, logits: np.ndarray) -> set[tuple[int, int]]:
    # The frozen teacher's BIOES transitions and boundary weights.
    emissions = logits[0, :, :5].copy()
    starts, ends = logits[0, :, 5], logits[0, :, 6]
    emissions[:, B] += _BOUNDARY_WEIGHT * starts
    emissions[:, E] += _BOUNDARY_WEIGHT * ends
    emissions[:, S] += _BOUNDARY_WEIGHT * (starts + ends)
    scores = emissions[0].copy()
    scores[[I, E]] = -np.inf
    history = []
    columns = np.arange(5)
    for emission in emissions[1:]:
        candidates = scores[:, None] + _TRANSITIONS
        choices = candidates.argmax(axis=0)
        history.append(choices)
        scores = candidates[choices, columns] + emission
    scores[[B, I]] = -np.inf
    tags = [int(scores.argmax())]
    for choices in reversed(history):
        tags.append(int(choices[tags[-1]]))

    spans = set()
    start = 0
    for index, state in enumerate(reversed(tags)):
        if state in (B, S):
            start = index
        if state in (E, S):
            raw = text[start:index + 1]
            if raw.strip():
                left = start + len(raw) - len(raw.lstrip())
                right = start + len(raw.rstrip())
                spans.add((left, right))
    return spans


class ThaiPersonNameDetector:
    type = DetectionType.PERSON_NAME

    def __init__(self, model_dir: str | Path) -> None:
        directory = Path(model_dir)
        for name, expected in _MODEL_FILES.items():
            with (directory / name).open("rb") as stream:
                if file_digest(stream, "sha256").hexdigest() != expected:
                    raise ValueError(f"Frozen person-name artifact checksum mismatch: {name}")

        self.tokenizer = Tokenizer.from_file(str(directory / "tokenizer.json"))
        available_cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1)
        compiled = ov.Core().compile_model(directory / "teacher-int8.xml", "CPU", {
            "INFERENCE_NUM_THREADS": min(6, available_cpus),
            "NUM_STREAMS": 1,
            "PERFORMANCE_HINT": "LATENCY",
            "INFERENCE_PRECISION_HINT": "f32",
            "ENABLE_HYPER_THREADING": False,
        })
        self._request = compiled.create_infer_request()
        self._output = compiled.output(0)
        self._lock = Lock()

    def _spans(self, text: str, encoded: dict[str, np.ndarray]) -> set[tuple[int, int]]:
        # FastAPI can call the same detector from multiple request threads.
        with self._lock:
            logits = self._request.infer(encoded, share_inputs=True, share_outputs=False)[self._output]
        return _decode(text, logits)

    def _windows(self, text: str):
        encoded = _encode(text, self.tokenizer)
        multiline = "\n" in text or "\r" in text
        if encoded["ids"].shape[1] <= _MAX_TOKENS and (len(text) <= _WINDOW_CHARS or not multiline):
            yield 0, len(text), encoded, False, False
            return

        # Keep complete lines together in long multiline documents.
        # Only lines that exceed the context need overlapping character windows.
        for line in re.finditer(r"[^\r\n]+", text):
            segment = line.group()
            encoded = _encode(segment, self.tokenizer)
            if encoded["ids"].shape[1] <= _MAX_TOKENS:
                yield line.start(), line.end(), encoded, False, False
                continue

            start = 0
            while start < len(segment):
                end = min(len(segment), start + _WINDOW_CHARS)
                encoded = _encode(segment[start:end], self.tokenizer)
                while encoded["ids"].shape[1] > _MAX_TOKENS:
                    end = start + (end - start) // 2
                    encoded = _encode(segment[start:end], self.tokenizer)
                yield line.start() + start, line.start() + end, encoded, start > 0, end < len(segment)
                if end == len(segment):
                    break
                start = end - min(_OVERLAP_CHARS, (end - start) // 2)

    def scan(self, text: str) -> list[Detection]:
        if not _THAI_LETTERS.search(text):
            return []
        spans = set()
        for start, end, encoded, split_left, split_right in self._windows(text):
            for left, right in self._spans(text[start:end], encoded):
                if (split_left and left == 0) or (split_right and right == end - start):
                    continue  # An overlapping window sees the artificial edge in context.
                spans.add((start + left, start + right))
        # BIOES returns hard span decisions. This fixed confidence is not a probability.
        return [Detection(self.type, left, right, 0.90) for left, right in sorted(spans)]
