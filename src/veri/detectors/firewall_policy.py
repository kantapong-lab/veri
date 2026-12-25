"""Find firewall policy actions in rule exports and change tickets."""
from __future__ import annotations

import json
import re

from .types import Detection, DetectionType

_ACTIONS = {"accept", "allow", "block", "deny", "drop", "permit", "reject"}
_RULE_KEYS = {"rule", "rule_name", "rulename"}
_SCOPE_KEYS = {
    "from", "to", "source", "destination", "source_zone", "destination_zone",
    "sourcezone", "destinationzone", "src_zone", "dst_zone",
}
_LOG_KEYS = {"timestamp", "event", "event_type", "eventtype", "src_ip", "dst_ip", "src", "dst"}
_JSON_OBJECT = re.compile(r'\{(?:[^{}"\\]|"(?:[^"\\]|\\.)*"){1,2048}\}')
_JSON_ACTION = re.compile(r'"action"\s*:\s*"(?P<value>[a-z]+)"', re.IGNORECASE)
_FIELD = re.compile(
    r'''(?<![\w-])(?P<key>[a-z][a-z0-9_-]*)[ \t]*=[ \t]*(?P<value>"[^"\r\n]*"|'[^'\r\n]*'|[^\s;,{"']+)''',
    re.IGNORECASE,
)
_TICKET = re.compile(r"\b(?:change[ -](?:ticket|request|record)|chg-[a-z0-9][a-z0-9-]*)\b", re.IGNORECASE)
_PARAGRAPH_BREAK = re.compile(r"\r?\n[ \t]*\r?\n")
_RULE_CHANGE = re.compile(
    r"\b(?:add|create|remove|delete|update|modify|disable|enable|replace|retire)\b[^.!?;]{0,100}?"
    r"\b(?P<policy>(?:(?:inbound|outbound|ingress|egress)[ \t]+)?"
    r"(?:firewall|allow|deny|drop|reject|permit|block)[ \t]+rule)\b",
    re.IGNORECASE,
)
_TICKET_ACTION = re.compile(
    r"(?:^|[.!?\n:])[ \t]*(?P<action>allow|deny|block|permit|reject|drop)\b"
    r"(?=[ \t]+(?:traffic|connections?|requests?|ingress|egress|from|to|source|destination)\b)",
    re.IGNORECASE,
)
_TICKET_SCOPE = re.compile(
    r"\b(?:sources?|destinations?|zones?|(?:worker|security|address) group|from\s+[^.!?;]{1,60}\s+to)\b",
    re.IGNORECASE,
)
_TICKET_WINDOW = 800


def _key(value: str) -> str:
    return value.casefold().replace("-", "_")


class FirewallPolicyDetector:
    type = DetectionType.FIREWALL_POLICY

    def scan(self, text: str) -> list[Detection]:
        spans: set[tuple[int, int]] = set()

        for match in _JSON_OBJECT.finditer(text):
            try:
                fields = {_key(key): value for key, value in json.loads(match[0]).items()}
            except ValueError:
                continue
            action = fields.get("action")
            if (
                not isinstance(action, str) or action.casefold() not in _ACTIONS
                or not fields.keys() & (_RULE_KEYS | {"name"})
                or not fields.keys() & _SCOPE_KEYS or fields.keys() & _LOG_KEYS
            ):
                continue
            action_match = _JSON_ACTION.search(text, *match.span())
            if action_match is not None and action_match["value"].casefold() == action.casefold():
                spans.add(action_match.span("value"))

        offset = 0
        for line in text.splitlines(keepends=True):
            fields = {_key(field["key"]): field for field in _FIELD.finditer(line)}
            if fields.keys() & _RULE_KEYS and fields.keys() & _SCOPE_KEYS and not fields.keys() & _LOG_KEYS:
                action_field = fields.get("action")
                if action_field is not None:
                    value = action_field["value"]
                    quoted = value.startswith(('"', "'"))
                    action = value[1:-1] if quoted else value.rstrip(".")
                    if action.casefold() in _ACTIONS:
                        start = offset + action_field.start("value") + int(quoted)
                        spans.add((start, start + len(action)))
            offset += len(line)

        for ticket in _TICKET.finditer(text):
            end = min(len(text), ticket.end() + _TICKET_WINDOW)
            if paragraph_break := _PARAGRAPH_BREAK.search(text, ticket.end(), end):
                end = paragraph_break.start()
            if _TICKET_SCOPE.search(text, ticket.end(), end):
                spans.update(match.span("policy") for match in _RULE_CHANGE.finditer(text, ticket.end(), end))
                scope = text[ticket.end():end]
                for match in _TICKET_ACTION.finditer(scope):
                    start, stop = match.span("action")
                    spans.add((ticket.end() + start, ticket.end() + stop))

        return [Detection(self.type, start, end, 1.0) for start, end in sorted(spans)]
