"""Verify gateway chat and file scans against a local mock AI upstream."""
from __future__ import annotations

import base64
import json
import uuid
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from smoke_docker_guard import docker, wait_for_health

IMAGE = "veri:gateway-smoke"
UPSTREAM = """
import base64
import json
from email import policy
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

class Handler(BaseHTTPRequestHandler):
    def send_json(self, body):
        data = json.dumps(body).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.send_json({'status': 'ok'})

    def do_POST(self):
        payload = self.rfile.read(int(self.headers['Content-Length']))
        if self.path == '/v1/chat/completions':
            received = json.loads(payload)
        elif self.path == '/v1/files':
            content_type = self.headers['Content-Type'].encode('ascii')
            form = BytesParser(policy=policy.default).parsebytes(
                b'Content-Type: ' + content_type + b'\\r\\n\\r\\n' + payload
            )
            parts = {part.get_param('name', header='content-disposition'): part for part in form.iter_parts()}
            received = {
                'filename': parts['file'].get_filename(),
                'contents': base64.b64encode(parts['file'].get_payload(decode=True)).decode(),
                'purpose': parts['purpose'].get_content(),
            }
        else:
            self.send_error(404)
            return
        events = Path('/data/audit.jsonl').read_text().splitlines()
        self.send_json({
            'received': received,
            'authorization': self.headers.get('Authorization'),
            'audit_events_on_arrival': len(events),
        })

HTTPServer(('0.0.0.0', 9100), Handler).serve_forever()
"""


def upload_request(gateway: str, authorization: str, filename: str, contents: bytes) -> Request:
    boundary = uuid.uuid4().hex
    body = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="purpose"\r\n\r\nuser_data\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        'Content-Type: application/octet-stream\r\n\r\n'
    ).encode() + contents + f"\r\n--{boundary}--\r\n".encode()
    return Request(
        f"{gateway}/v1/files", data=body, method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "Authorization": authorization},
    )


def main() -> None:
    docker("build", "--target", "guard", "--tag", IMAGE, ".")
    name = f"veri-gateway-smoke-{uuid.uuid4().hex[:12]}"
    docker(
        "run", "--detach", "--rm", "--name", name,
        "--publish", "127.0.0.1::8000", "--publish", "127.0.0.1::9100",
        "--env", "VERI_AI_UPSTREAM_URL=http://127.0.0.1:9100/v1/chat/completions",
        "--env", "VERI_AI_MAX_UPLOAD_BYTES=400000",
        "--env", "VERI_INTERNAL_DOMAINS=corp.example", IMAGE, capture=True,
    )
    try:
        docker("exec", "--detach", name, "python", "-u", "-c", UPSTREAM, capture=True)
        gateway = "http://" + docker("port", name, "8000/tcp", capture=True)
        upstream = "http://" + docker("port", name, "9100/tcp", capture=True)
        wait_for_health(gateway)
        wait_for_health(upstream)

        internal_url = "https://support.corp.example/admin"
        password = "synthetic gateway pass 57!"
        private_ip = "10.24.18.7"
        authorization = "Bearer synthetic-upstream-auth-47"
        chat = {
            "model": "mock-model",
            "messages": [
                {"role": "system", "content": f"Use the support portal at {internal_url}"},
                {"role": "user", "content": [
                    {"type": "text", "text": f'DB_PASSWORD="{password}"'},
                    {"type": "text", "text": f"\nReport state for worker {private_ip}."},
                ]},
            ],
            "temperature": 0.2,
        }
        request = Request(
            f"{gateway}/v1/chat/completions", data=json.dumps(chat).encode(), method="POST",
            headers={"Content-Type": "application/json", "Authorization": authorization},
        )
        with urlopen(request, timeout=5) as response:
            assert response.status == 200
            request_id = response.headers["X-Request-ID"]
            receipt = json.load(response)
        assert receipt == {"received": chat, "authorization": authorization, "audit_events_on_arrival": 1}

        audit = docker("exec", name, "cat", "/data/audit.jsonl", capture=True)
        event = json.loads(audit)
        assert event["request_id"] == request_id
        assert event["source"] == "ai_gateway"
        assert event["profile"] == "monitor" and event["action"] == "BLOCK"
        assert event["counts"] == {"INTERNAL_HOST": 1, "PRIVATE_IP": 1, "SECRET": 1}
        assert not any(value in audit for value in (internal_url, password, private_ip, authorization))
        print("PASS  gateway scanned the chat before forwarding it with unchanged message content")
        print("PASS  audit recorded monitor/BLOCK and three detection types without prompt values")

        uploads = (
            ("worker.txt", f'DB_PASSWORD="{password}"'.encode(), {"SECRET": 1}, "BLOCK", "scanned"),
            ("workers.csv", f"service,ip\r\nworker,{private_ip}\r\n".encode(), {"PRIVATE_IP": 1}, "MASK", "scanned"),
            ("gateway.log", f"Gateway target {internal_url}\n".encode("utf-8-sig"), {"INTERNAL_HOST": 1}, "MASK", "scanned"),
            ("workers.tsv", f"worker\t{private_ip}\n".encode("utf-16"), {"PRIVATE_IP": 1}, "MASK", "scanned"),
            ("long.log", (f"Gateway target {internal_url}\n" + "worker active\n" * 800).encode(), {"INTERNAL_HOST": 1}, "MASK", "partial"),
            ("snapshot.bin", b"\xff\x00" * 150_000, {}, None, "unscanned"),
            ("report.pdf", b"%PDF-1.4\nTest PDF container\n%%EOF\n", {}, None, "unscanned"),
        )
        upload_ids = []
        for index, (filename, contents, _, _, scan_status) in enumerate(uploads, start=2):
            request = upload_request(gateway, authorization, filename, contents)
            with urlopen(request, timeout=5) as response:
                assert response.status == 200
                assert response.headers["X-VERI-Scan-Status"] == scan_status
                upload_ids.append(response.headers["X-Request-ID"])
                receipt = json.load(response)
            assert receipt == {
                "received": {"filename": filename, "contents": base64.b64encode(contents).decode(), "purpose": "user_data"},
                "authorization": authorization,
                "audit_events_on_arrival": index,
            }

        try:
            with urlopen(upload_request(gateway, authorization, "oversized.bin", b"\x00" * 400_001), timeout=5):
                raise AssertionError("Oversized upload was accepted")
        except HTTPError as exc:
            assert exc.code == 413 and json.load(exc)["error"]["code"] == "payload_too_large"

        audit = docker("exec", name, "cat", "/data/audit.jsonl", capture=True)
        events = [json.loads(line) for line in audit.splitlines()]
        assert len(events) == 1 + len(uploads)
        for event, request_id, (_, contents, counts, action, scan_status) in zip(
            events[1:], upload_ids, uploads, strict=True
        ):
            assert event["request_id"] == request_id and event["source"] == "ai_gateway_upload"
            assert event["profile"] == "monitor" and event["action"] == action
            assert event["counts"] == counts and event["scan_status"] == scan_status
            assert event["file_bytes"] == len(contents)
        assert next(event for event in events if event.get("scan_status") == "partial")["text_len"] == 10_000
        assert not any(value in audit for value in (internal_url, password, private_ip, authorization))
        print("PASS  text, partial, and binary uploads preserved their original bytes and reported scan coverage")
        print("PASS  a 300,000-byte binary was forwarded and an oversized upload was rejected")
    except Exception:
        docker("logs", name)
        raise
    finally:
        docker("stop", name, capture=True)


if __name__ == "__main__":
    main()
