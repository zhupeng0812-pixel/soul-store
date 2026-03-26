from __future__ import annotations

import importlib.util
import json
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]


class FakeResponse:
    def __init__(self, payload: dict):
        self._payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self) -> bytes:
        return json.dumps(self._payload).encode("utf-8")


def _load_module(path: Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_dingtalk_gateway_client_builds_send_message_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk/tools/gateway_client.py", "dingtalk_gateway_client")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"message_id": "out-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.send_message(chat_id="chat-001", text="hello", trace_id="trace-001")

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/messages/send"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["conversation_ref"]["chat_id"] == "chat-001"
    assert captured["body"]["text"] == "hello"
    assert captured["body"]["trace_id"] == "trace-001"


def test_dingtalk_gateway_client_builds_send_message_request_with_staff_id():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk/tools/gateway_client.py", "dingtalk_gateway_client_staff_id")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"message_id": "out-002"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.send_message(staff_id="staff-001", text="hello staff", trace_id="trace-002")

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/messages/send"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["user_ref"]["staff_id"] == "staff-001"
    assert "conversation_ref" not in captured["body"] or captured["body"]["conversation_ref"] == {}
    assert captured["body"]["text"] == "hello staff"
    assert captured["body"]["trace_id"] == "trace-002"


def test_dingtalk_ops_gateway_client_builds_ack_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-ops/tools/gateway_client.py", "dingtalk_ops_gateway_client")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = req.data
        return FakeResponse({"ok": True, "data": {"status": "acknowledged"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.ack_event("evt-001")

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/events/evt-001/ack"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] is None


def test_dingtalk_ops_gateway_client_builds_verify_config_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-ops/tools/gateway_client.py", "dingtalk_ops_gateway_client_verify")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = req.data
        return FakeResponse({"ok": True, "data": {"token_probe_ok": True}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.verify_config()

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/dingtalk/verify-config"
    assert captured["method"] == "GET"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] is None


def test_dingtalk_docs_gateway_client_builds_start_auth_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = json.loads(req.data.decode("utf-8"))
        return FakeResponse({"ok": True, "data": {"auth_request_id": "docauthreq-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.start_authorization(
        soul_user_id="user-001",
        capability_set=["docs.read_meta", "docs.overwrite"],
        union_id="union-001",
    )

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/authorizations/start"
    assert captured["method"] == "POST"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"]["principal_ref"]["soul_user_id"] == "user-001"
    assert captured["body"]["principal_ref"]["union_id"] == "union-001"
    assert captured["body"]["capability_set"] == ["docs.read_meta", "docs.overwrite"]


def test_dingtalk_docs_gateway_client_builds_get_resource_request():
    captured: dict = {}
    module = _load_module(REPO_ROOT / "skills/dingtalk-docs/tools/gateway_client.py", "dingtalk_docs_gateway_client_resource")

    def opener(req):
        captured["url"] = req.full_url
        captured["method"] = req.get_method()
        captured["headers"] = dict(req.header_items())
        captured["body"] = req.data
        return FakeResponse({"ok": True, "data": {"resource_id": "doc-001"}})

    client = module.GatewayClient(
        base_url="http://gateway.local",
        token="internal-token",
        opener=opener,
    )

    response = client.get_resource(
        resource_id="doc-001",
        soul_user_id="user-001",
        staff_id="staff-001",
    )

    assert response["ok"] is True
    assert captured["url"] == "http://gateway.local/api/v1/internal/docs/resources/doc-001?soul_user_id=user-001&staff_id=staff-001"
    assert captured["method"] == "GET"
    assert captured["headers"]["Authorization"] == "Bearer internal-token"
    assert captured["body"] is None
