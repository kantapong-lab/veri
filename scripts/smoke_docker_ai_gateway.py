"""Verify one monitor-mode gateway request against a local mock AI upstream."""
from __future__ import annotations

import json
import uuid
from urllib.request import Request, urlopen

from smoke_docker_guard import docker, wait_for_health

IMAGE = "veri:gateway-smoke"
UPSTREAM = """
import json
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
        if self.path != '/v1/chat/completions':
            self.send_error(404)
            return
        payload = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        events = Path('/data/audit.jsonl').read_text().splitlines()
        self.send_json({
            'received': payload,
            'authorization': self.headers.get('Authorization'),
            'audit_events_on_arrival': len(events),
        })

HTTPServer(('0.0.0.0', 9100), Handler).serve_forever()
"""


def main() -> None:
    docker("build", "--target", "guard", "--tag", IMAGE, ".")
    name = f"veri-gateway-smoke-{uuid.uuid4().hex[:12]}"
    docker(
        "run", "--detach", "--rm", "--name", name,
        "--publish", "127.0.0.1::8000", "--publish", "127.0.0.1::9100",
        "--env", "VERI_AI_UPSTREAM_URL=http://127.0.0.1:9100/v1/chat/completions",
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
    except Exception:
        docker("logs", name)
        raise
    finally:
        docker("stop", name, capture=True)


if __name__ == "__main__":
    main()
