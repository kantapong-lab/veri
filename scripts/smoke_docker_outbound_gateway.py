"""Verify an ordinary client request is mirrored to VERI by NGINX."""
from __future__ import annotations

import base64
import json
import time
import uuid
from collections import Counter
from contextlib import ExitStack
from urllib.request import Request, urlopen

from smoke_docker_guard import ROOT, docker, wait_for_health

IMAGE = "veri:outbound-gateway-smoke"
UPSTREAM = """
import base64
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        result = json.dumps({
            'path': self.path,
            'body': base64.b64encode(body).decode(),
            'authorization': self.headers.get('Authorization'),
            'gateway_token': self.headers.get('X-VERI-Gateway-Token'),
        }).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(result)))
        self.end_headers()
        self.wfile.write(result)

HTTPServer(('0.0.0.0', 9100), Handler).serve_forever()
"""


def main() -> None:
    docker("build", "--target", "guard", "--tag", IMAGE, ".")
    suffix = uuid.uuid4().hex[:12]
    network = f"veri-egress-net-{suffix}"
    veri = f"veri-egress-scan-{suffix}"
    gateway = f"veri-egress-proxy-{suffix}"
    token = uuid.uuid4().hex
    template_dir = ROOT / "deploy" / "nginx"

    with ExitStack() as cleanup:
        docker("network", "create", network, capture=True)
        cleanup.callback(docker, "network", "rm", network, capture=True)
        docker(
            "run", "--detach", "--rm", "--name", veri, "--network", network, "--network-alias", "veri",
            "--env", f"VERI_OUTBOUND_GATEWAY_TOKEN={token}", "--env", "VERI_INTERNAL_DOMAINS=corp.example",
            "--publish", "127.0.0.1::8000", IMAGE, capture=True,
        )
        cleanup.callback(docker, "stop", veri, capture=True)
        docker("exec", "--detach", veri, "python", "-u", "-c", UPSTREAM, capture=True)
        scan_base = "http://" + docker("port", veri, "8000/tcp", capture=True)
        wait_for_health(scan_base)
        docker(
            "run", "--detach", "--rm", "--name", gateway, "--network", network,
            "--publish", "127.0.0.1::8080",
            "--mount", f"type=bind,source={template_dir},target=/etc/nginx/templates,readonly",
            "--env", "NGINX_ENVSUBST_FILTER=^VERI_", "--env", "VERI_DESTINATION_URL=http://veri:9100",
            "--env", "VERI_OUTBOUND_SCAN_URL=http://veri:8000/v1/gateway/outbound",
            "--env", f"VERI_OUTBOUND_GATEWAY_TOKEN={token}", "nginx:stable-alpine", capture=True,
        )
        cleanup.callback(docker, "stop", gateway, capture=True)
        proxy = "http://" + docker("port", gateway, "8080/tcp", capture=True)
        wait_for_health(proxy + "/_veri_gateway")

        password = "synthetic-egress-password-39"
        private_ip = "10.24.18.7"
        internal_host = "https://support.corp.example/workers"
        authorization = "Bearer synthetic-application-auth-56"
        path = "/notes?team=service-desk"
        contents = json.dumps({"note": f'DB_PASSWORD="{password}"\nCheck {private_ip} at {internal_host}'}).encode()
        request = Request(
            proxy + path, data=contents, method="POST",
            headers={"Content-Type": "application/json", "Authorization": authorization},
        )
        with urlopen(request, timeout=5) as response:
            assert response.status == 200
            receipt = json.load(response)
        assert receipt == {
            "path": path, "body": base64.b64encode(contents).decode(),
            "authorization": authorization, "gateway_token": None,
        }

        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            audit = docker("exec", veri, "cat", "/data/audit.jsonl", capture=True)
            if audit:
                break
            time.sleep(0.25)
        else:
            raise AssertionError("The mirrored request was not audited")
        event = json.loads(audit)
        assert event["source"] == "outbound_gateway" and event["scan_status"] == "scanned"
        assert event["profile"] == "monitor" and event["action"] == "BLOCK"
        assert Counter(event["counts"]) == {"SECRET": 1, "PRIVATE_IP": 1, "INTERNAL_HOST": 1}
        assert not any(value in audit for value in (password, private_ip, internal_host, authorization, token))
        print("PASS  NGINX mirrored an ordinary outbound request without a client call to VERI")
        print("PASS  VERI recorded three monitor findings and the upstream received the original request")


if __name__ == "__main__":
    main()
