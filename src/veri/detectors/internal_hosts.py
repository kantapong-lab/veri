"""Mask configured DNS names and URLs that point at them."""
from __future__ import annotations

import re
from urllib.parse import urlsplit

from .email import is_scp_remote
from .types import Detection, DetectionType

_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_URL_CHARS = r'''[^\s<>"'`\\]'''
_CANDIDATE = re.compile(
    r"(?P<url>(?<![\w/.+@-])(?:[a-z][a-z0-9+.-]*:)?//" + _URL_CHARS + r"+)"
    r"|(?<![\w.-])(?P<host>[a-z0-9-]+(?:\.[a-z0-9-]+)*\.?)(?![\w.@-])"
    r"(?::[0-9]+)?(?:[/?#]" + _URL_CHARS + r"*)?",
    re.IGNORECASE,
)


def _trim_url(value: str) -> str:
    value = value.rstrip(".,;:!?")
    for opening, closing in (("(", ")"), ("[", "]"), ("{", "}")):
        if value.endswith(closing):
            excess = value.count(closing) - value.count(opening)
            length = len(value) - len(value.rstrip(closing))
            value = value[:len(value) - min(length, max(0, excess))]
    return value


class InternalHostDetector:
    type = DetectionType.INTERNAL_HOST

    def __init__(self, domains: tuple[str, ...]) -> None:
        normalized = set()
        for entry in domains:
            if not entry.strip():
                continue
            domain = entry.strip().lower().removeprefix(".").removesuffix(".")
            if len(domain) > 253 or any(not _LABEL.fullmatch(label) for label in domain.split(".")):
                raise ValueError("VERI_INTERNAL_DOMAINS must contain comma-separated DNS names")
            normalized.add(domain)
        self.domains = frozenset(normalized)

    def scan(self, text: str) -> list[Detection]:
        if not self.domains:
            return []
        found = []
        for match in _CANDIDATE.finditer(text):
            value = _trim_url(match[0])
            if match["url"] is None:
                host = match["host"]
                if match.start() > 0 and text[match.start() - 1] == "@":
                    if not is_scp_remote(text, match.end("host")):
                        continue
                    value = host
            else:
                try:
                    host = urlsplit(value).hostname
                except ValueError:
                    continue
            if host is None or len(host) > 254:
                continue
            labels = host.lower().removesuffix(".").split(".")
            if any(".".join(labels[i:]) in self.domains for i in range(len(labels))):
                found.append(Detection(self.type, match.start(), match.start() + len(value), 1.0))
        return found
