"""Find reported security issues associated with an internal asset."""
from __future__ import annotations

import json
import re

from .types import Detection, DetectionType

_ASSET_TYPES = {DetectionType.INTERNAL_HOST, DetectionType.PRIVATE_IP}
_ASSET_KEYS = {"asset", "affected_asset", "target", "host", "hostname", "ip", "ip_address"}
_FINDING_KEYS = {"finding", "finding_title", "issue", "vulnerability", "title", "plugin_name", "check_name"}
_REPORT_KEYS = {"scanner", "scanner_name", "scan_id", "plugin_id", "check_id", "finding_id", "security_ticket"}
_CLEAR_STATUSES = {"pass", "passed", "clean", "not affected", "false positive", "reference only"}
_JSON_OBJECT = re.compile(r'\{(?:[^{}"\\]|"(?:[^"\\]|\\.)*"){1,2048}\}')
_JSON_FIELD = re.compile(r'"(?P<key>[a-z][a-z0-9_-]*)"\s*:\s*"(?P<value>(?:[^"\\]|\\.)*)"', re.IGNORECASE)
_PARAGRAPH = re.compile(r"\S.*?(?=\r?\n[ \t]*\r?\n|\Z)", re.DOTALL)
_CONTEXT = re.compile(
    r"\b(?:(?:internal|security|scanner|scan|vulnerability) (?:finding|ticket|report|result)"
    r"|(?:security|compliance|vulnerability) scan(?:ner)?|(?:SEC|VULN)-[a-z0-9-]+)\b",
    re.IGNORECASE,
)
_PUBLIC_REFERENCE = re.compile(r"^[ \t]*(?:public advisory|vendor advisory|reference only)\b", re.IGNORECASE)
_BARE_CVE = re.compile(r"CVE-[0-9]{4}-[0-9]{4,}", re.IGNORECASE)
_TEXT_ASSET = re.compile(
    r"^[ \t]*(?:affected[ _-]+asset|asset|target|host(?:name)?|ip(?:[ _-]address)?)[ \t]*[:=][ \t]*(?P<value>[^\r\n]+)",
    re.IGNORECASE | re.MULTILINE,
)
_TEXT_FINDING = re.compile(
    r"^[ \t]*(?:finding(?:[ _-]title)?|issue|vulnerability|plugin[ _-]name|check[ _-]name)"
    r"[ \t]*[:=][ \t]*(?P<value>[^\r\n]+)",
    re.IGNORECASE | re.MULTILINE,
)
_ISSUE = re.compile(
    r"\b(?:(?:obsolete|deprecated|insecure|weak|legacy) (?:TLS|SSL)(?: (?:policy|protocols?|versions?|configuration|ciphers?))?"
    r"|(?:expired|untrusted|self-signed) (?:(?:TLS|SSL) )?certificates?"
    r"|missing (?:security )?patch(?:es)?|unpatched (?:service|software|system)|default credentials"
    r"|(?:missing|disabled) (?:authentication|MFA)|vulnerable to CVE-[0-9]{4}-[0-9]{4,})\b",
    re.IGNORECASE,
)
_CLAUSE_BREAK = re.compile(r"\r?\n|(?<=[.!?])[ \t]+")
_NEGATED_PREFIX = re.compile(r"\b(?:no|without|not)[ \t]+(?:evidence of[ \t]+)?\Z", re.IGNORECASE)
_NEGATED_SUFFIX = re.compile(r"[ \t]+(?:(?:was|is)[ \t]+)?(?:not (?:detected|found|present)|ruled out)\b", re.IGNORECASE)


def _reported_value(value: str) -> bool:
    value = value.strip()
    return bool(value and not _PUBLIC_REFERENCE.match(value) and not _BARE_CVE.fullmatch(value))


class SecurityFindingDetector:
    type = DetectionType.SECURITY_FINDING

    def scan(self, text: str, detections: list[Detection]) -> list[Detection]:
        assets = [d for d in detections if d.type in _ASSET_TYPES]
        if not assets:
            return []

        spans: set[tuple[int, int]] = set()
        json_records = list(_JSON_OBJECT.finditer(text))
        for record in json_records:
            try:
                data = {key.casefold().replace("-", "_"): value for key, value in json.loads(record[0]).items()}
            except ValueError:
                continue
            fields = {
                field["key"].casefold().replace("-", "_"): field
                for field in _JSON_FIELD.finditer(text, *record.span())
            }
            if not data.keys() & (_REPORT_KEYS | {"finding", "finding_title", "vulnerability"}):
                continue
            status = data.get("status")
            if isinstance(status, str) and status.casefold().replace("_", " ").replace("-", " ").strip() in _CLEAR_STATUSES:
                continue
            if any(
                field.start("value") <= asset.start and asset.end <= field.end("value")
                for key, field in fields.items() if key in _ASSET_KEYS
                for asset in assets
            ):
                for key, field in fields.items():
                    if key in _FINDING_KEYS and _reported_value(field["value"]):
                        if key == "title" and not (
                            data.keys() & {"finding_id", "plugin_id", "check_id", "severity"}
                            or _ISSUE.search(field["value"])
                        ):
                            continue
                        spans.add(field.span("value"))

        for record in _PARAGRAPH.finditer(text):
            start, end = record.span()
            if _PUBLIC_REFERENCE.match(text, start, end):
                continue
            record_assets = [asset for asset in assets if start <= asset.start and asset.end <= end]
            if not record_assets:
                continue
            asset_fields = list(_TEXT_ASSET.finditer(text, start, end))
            has_labeled_asset = any(
                field.start("value") <= asset.start and asset.end <= field.end("value")
                for field in asset_fields for asset in record_assets
            )
            finding_fields = list(_TEXT_FINDING.finditer(text, start, end))
            if has_labeled_asset:
                spans.update(field.span("value") for field in finding_fields if _reported_value(field["value"]))
            if finding_fields or _CONTEXT.search(text, start, end):
                for issue in _ISSUE.finditer(text, start, end):
                    if any(record.start() <= issue.start() < record.end() for record in json_records):
                        continue
                    if _NEGATED_PREFIX.search(text[max(start, issue.start() - 24):issue.start()]) or _NEGATED_SUFFIX.match(text, issue.end(), end):
                        continue
                    if has_labeled_asset or any(
                        not _CLAUSE_BREAK.search(
                            text, min(issue.end(), asset.end), max(issue.start(), asset.start)
                        )
                        for asset in record_assets
                    ):
                        spans.add(issue.span())

        # Preserve the existing spans and top-level action when a finding quotes protected data.
        found = []
        for start, end in sorted(spans, key=lambda span: (span[0], -span[1])):
            if found and start < found[-1].end:
                continue
            if not any(start < other.end and other.start < end for other in detections):
                found.append(Detection(self.type, start, end, 1.0))
        return found
