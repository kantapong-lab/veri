"""Detect credentials in pasted HTTP headers and configuration assignments."""
from __future__ import annotations

import re
from collections.abc import Iterator

_QUOTED = r'''"(?:[^"\\\r\n]|\\[^\r\n])*"''' + r"|'(?:[^'\\\r\n]|\\[^\r\n])*'"
_QUOTED_VALUE = re.compile(_QUOTED)
_LINE_VALUE = re.compile(r"[^\r\n]*")
_KEY_START = r"(?<![\w-])(?P<quote>[\"']?)"
_CREDENTIAL_NAME = (
    r"(?:[a-z0-9]+[_-])*(?:password|passwd|passphrase|api[_-]?key|"
    r"client[_-]?secret|secret[_-]?access[_-]?key|(?:(?:access|refresh|auth|session)[_-]?)?token)"
)
_CONFIG_VALUE = (
    _QUOTED + r'''|\[redacted\](?=$|[\s,;#}\]])|\$\{[a-z_][a-z0-9_]*\}|[^\s"'`,;#}\]]+'''
)
_HEADER = re.compile(
    _KEY_START + r"(?P<name>(?:proxy-)?authorization|(?:set-)?cookie)"
    r"(?P=quote)[ \t]*:[ \t]*",
    re.IGNORECASE,
)
_CONFIG = re.compile(
    _KEY_START + rf"(?P<name>{_CREDENTIAL_NAME})(?P=quote)[ \t]*"
    rf"(?P<separator>[:=])[ \t]*(?P<value>{_CONFIG_VALUE})",
    re.IGNORECASE,
)
_YAML_ENV = re.compile(
    r"^(?P<indent> *)-(?P<gap> +)name:[ \t]*(?P<quote>[\"']?)"
    + _CREDENTIAL_NAME
    + r"(?P=quote)[ \t]*(?:\#[^\r\n]*)?\r?\n"
    + rf"(?P=indent) (?P=gap)value:[ \t]*(?P<value>{_CONFIG_VALUE})",
    re.IGNORECASE | re.MULTILINE,
)
_YAML_BLOCK = re.compile(r"[|>](?:[1-9][+-]?|[+-][1-9]?)?")
_YAML_LINE = re.compile(r"(?P<indent> *)(?P<value>[^\r\n]*)(?:\r\n?|\n|\Z)")
_PAGINATION = re.compile(r"(?<![\w-])pagination\.\Z", re.IGNORECASE)
_AUTH = re.compile(r"[ \t]*(?:bearer|basic)[ \t]+(?P<value>[^\s\"'`,;]+)", re.IGNORECASE)
_COOKIE = re.compile(
    r"(?:^|;)[ \t]*(?P<name>[^\s=;]+)[ \t]*=[ \t]*(?P<value>" + _QUOTED
    + r'''|[^\s"'`,;]+)?''',
)
_THEME_VALUES = {"dark", "light", "system", "auto"}
_PLACEHOLDER = re.compile(
    r"(?:redacted|placeholder|dummy|changeme|example|your[_-][a-z0-9_-]+|x{4,}|\*+|"
    r"\[redacted\]|<[^<>]+>|\$\{[a-z_][a-z0-9_]*\}|\$[a-z_][a-z0-9_]*)",
    re.IGNORECASE,
)


def _credential_span(value: str, start: int, *, config: bool = False) -> tuple[int, int] | None:
    if value[:1] in ('"', "'") and value[-1:] == value[0]:
        value = value[1:-1]
        start += 1
    elif config and value.lower() in {"null", "none", "true", "false"}:
        return None
    if value.strip() and not _PLACEHOLDER.fullmatch(value):
        return start, start + len(value)
    return None


def _yaml_block_span(text: str, marker_end: int, indent: int) -> tuple[int, int] | None:
    marker_line = _YAML_LINE.match(text, marker_end)
    if marker_line["value"].strip() and not marker_line["value"].lstrip().startswith("#"):
        return None
    start = end = None
    pos = marker_line.end()
    while pos < len(text):
        line = _YAML_LINE.match(text, pos)
        value = line["value"].rstrip()
        if value:
            if len(line["indent"]) <= indent:
                break
            if start is None:
                start = line.start("value")
            end = line.start("value") + len(value)
        pos = line.end()
    if start is not None and not _PLACEHOLDER.fullmatch(text[start:end]):
        return start, end
    return None


def credential_spans(text: str) -> Iterator[tuple[int, int]]:
    for match in _HEADER.finditer(text):
        offset = match.end()
        name = match["name"].lower()
        if name.endswith("authorization"):
            if text[offset:offset + 1] in ('"', "'"):
                offset += 1
            auth = _AUTH.match(text, offset)
            if auth and (span := _credential_span(auth["value"], auth.start("value"))):
                yield span
            continue

        value = _LINE_VALUE.match(text, offset)[0]
        if (quoted := _QUOTED_VALUE.match(value)) is not None:
            value = quoted[0][1:-1]
            offset += 1
        for field in _COOKIE.finditer(value):
            if name == "set-cookie" and field.start() != 0:
                break
            scalar = field["value"]
            if scalar and (span := _credential_span(scalar, offset + field.start("value"))):
                start, end = span
                if field["name"].lower() != "theme" or text[start:end].lower() not in _THEME_VALUES:
                    yield span
            if name == "set-cookie":
                break

    for match in _CONFIG.finditer(text):
        key_start = match.start("name")
        if match["name"].lower() == "token" and _PAGINATION.search(text[max(0, key_start - 12):key_start]):
            continue
        value = match["value"]
        if match["separator"] == ":" and _YAML_BLOCK.fullmatch(value):
            prefix = text[text.rfind("\n", 0, match.start()) + 1:match.start()]
            if not prefix.strip(" "):
                if span := _yaml_block_span(text, match.end("value"), len(prefix)):
                    yield span
                continue
        if span := _credential_span(value, match.start("value"), config=True):
            yield span

    for match in _YAML_ENV.finditer(text):
        sibling_indent = len(match["indent"]) + 1 + len(match["gap"])
        value = match["value"]
        if _YAML_BLOCK.fullmatch(value):
            span = _yaml_block_span(text, match.end("value"), sibling_indent)
        else:
            span = _credential_span(value, match.start("value"), config=True)
        if span:
            yield span
