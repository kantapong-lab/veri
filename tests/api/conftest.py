import pytest
from fastapi.testclient import TestClient

from veri.api.app import create_app
from veri.api.config import Config


@pytest.fixture
def audit_path(tmp_path):
    return tmp_path / "audit" / "audit.jsonl"


@pytest.fixture
def make_client(audit_path):
    def _make(**overrides):
        cfg = Config(audit_log_path=str(overrides.pop("audit_log_path", audit_path)), **overrides)
        return TestClient(create_app(cfg), raise_server_exceptions=False)

    return _make


@pytest.fixture
def client(make_client):
    return make_client()
