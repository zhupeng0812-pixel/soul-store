from __future__ import annotations

from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient
import pytest

from app.config import GatewaySettings
from app.main import create_app


def _client() -> TestClient:
    app = create_app(
        {
            "database_path": ":memory:",
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "docs-app-key",
            "app_secret": "docs-app-secret",
            "docs_auth_redirect_uri": "https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback",
            "docs_read_meta_scope": "Wiki.Node.Read",
            "docs_create_folder_scope": "Document.WorkspaceDocument.Write",
            "docs_overwrite_scope": "Document.Document.Write",
            "docs_workbook_read_scope": "Document.Workbook.Read",
            "docs_workbook_write_scope": "Document.Workbook.Write",
        }
    )

    class FakeDingtalkClient:
        def build_user_authorization_url(self, *, redirect_uri: str, state: str, scope_codes: list[str]):
            scope = "%20".join(scope_codes)
            return (
                "https://login.dingtalk.com/oauth2/auth?"
                f"client_id=docs-app-key&redirect_uri={redirect_uri}&state={state}&response_type=code&prompt=consent&scope={scope}"
            )

        def exchange_user_access_token(self, auth_code: str):
            assert auth_code == "docs-auth-code-001"
            return {
                "accessToken": "user-app-token-001",
                "refreshToken": "refresh-token-001",
                "expireIn": 7200,
                "corpId": "dingcorp-001",
            }

        def get_wiki_node(self, *, node_id: str, operator_id: str, user_access_token: str):
            assert node_id == "doc-001"
            assert operator_id == "union-001"
            assert user_access_token == "user-app-token-001"
            return {
                "node": {
                    "nodeId": "doc-001",
                    "workspaceId": "workspace-001",
                    "name": "需求评审",
                    "type": "file",
                    "category": "doc",
                    "url": "https://alidocs.dingtalk.com/i/nodes/doc-001",
                    "hasChildren": False,
                }
            }

        def create_knowledge_doc(
            self,
            *,
            workspace_id: str,
            operator_id: str,
            name: str,
            doc_type: str,
            parent_node_id: str | None,
            user_access_token: str,
        ):
            assert workspace_id == "workspace-001"
            assert operator_id == "union-001"
            assert name == "周会纪要"
            assert doc_type == "folder"
            assert parent_node_id == "parent-001"
            assert user_access_token == "user-app-token-001"
            return {
                "workspaceId": "workspace-001",
                "nodeId": "folder-001",
                "docKey": "",
                "url": "https://alidocs.dingtalk.com/i/spaces/workspace-001/nodes/folder-001",
            }

    app.state.dingtalk_client = FakeDingtalkClient()
    return TestClient(app)


def _start_docs_authorization(client: TestClient, *, capability_set: list[str] | None = None) -> dict:
    response = client.post(
        "/api/v1/internal/docs/authorizations/start",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "capability_set": capability_set or ["docs.read_meta", "docs.overwrite"],
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["data"]


def test_start_docs_authorization_creates_pending_request_and_status(tmp_path):
    client = _client()

    started = _start_docs_authorization(client)

    assert started["status"] == "pending"
    assert started["auth_request_id"]
    assert "login.dingtalk.com/oauth2/auth" in started["auth_url"]
    assert started["scope_codes"] == [
        "openid",
        "corpid",
        "Document.Document.Write",
        "Document.Workbook.Read",
        "Document.Workbook.Write",
        "Wiki.Node.Read",
    ]

    request_detail = client.get(
        f"/api/v1/internal/docs/authorizations/{started['auth_request_id']}",
        headers={"Authorization": "Bearer test-internal-token"},
    )
    assert request_detail.status_code == 200, request_detail.text
    assert request_detail.json()["data"]["status"] == "pending"

    status_response = client.get(
        "/api/v1/internal/docs/authorizations/status",
        headers={"Authorization": "Bearer test-internal-token"},
        params={
            "soul_user_id": "user-001",
            "union_id": "union-001",
            "staff_id": "staff-001",
            "corp_id": "dingcorp-001",
            "capability_set": "docs.read_meta,docs.overwrite",
        },
    )
    assert status_response.status_code == 200, status_response.text
    assert status_response.json()["data"]["status"] == "pending"


def test_docs_authorization_callback_marks_request_granted_and_stores_token():
    client = _client()
    started = _start_docs_authorization(client)
    auth_url = started["auth_url"]
    state = parse_qs(urlparse(auth_url).query)["state"][0]

    callback = client.get(
        "/api/v1/dingtalk/docs/authorizations/callback",
        params={"authCode": "docs-auth-code-001", "state": state},
    )
    assert callback.status_code == 200, callback.text
    assert "docs authorization completed" in callback.text.lower()

    status_response = client.get(
        "/api/v1/internal/docs/authorizations/status",
        headers={"Authorization": "Bearer test-internal-token"},
        params={
            "soul_user_id": "user-001",
            "union_id": "union-001",
            "staff_id": "staff-001",
            "corp_id": "dingcorp-001",
            "capability_set": "docs.read_meta,docs.overwrite",
        },
    )
    assert status_response.status_code == 200, status_response.text
    body = status_response.json()["data"]
    assert body["status"] == "granted"
    assert body["principal_ref"]["soul_user_id"] == "user-001"
    assert body["capability_set"] == ["docs.overwrite", "docs.read_meta"]


def test_docs_resource_requires_authorization_when_missing():
    client = _client()

    response = client.get(
        "/api/v1/internal/docs/resources/doc-001",
        headers={"Authorization": "Bearer test-internal-token"},
        params={"soul_user_id": "user-001"},
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "authorization_required"


def test_start_docs_authorization_reports_missing_scope_setting_names():
    app = create_app(
        {
            "database_path": ":memory:",
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "docs-app-key",
            "app_secret": "docs-app-secret",
            "docs_auth_redirect_uri": "https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback",
        }
    )

    class FakeDingtalkClient:
        def build_user_authorization_url(self, *, redirect_uri: str, state: str, scope_codes: list[str]):
            return "https://example.com/auth"

    app.state.dingtalk_client = FakeDingtalkClient()
    client = TestClient(app)

    response = client.post(
        "/api/v1/internal/docs/authorizations/start",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
            },
            "capability_set": ["docs.read_meta", "docs.overwrite"],
        },
    )

    assert response.status_code == 409
    detail = str(response.json()["detail"])
    assert "DINGTALK_GATEWAY_DOCS_READ_META_SCOPE" in detail
    assert "DINGTALK_GATEWAY_DOCS_OVERWRITE_SCOPE" in detail
    assert "DINGTALK_GATEWAY_DOCS_WORKBOOK_READ_SCOPE" in detail
    assert "DINGTALK_GATEWAY_DOCS_WORKBOOK_WRITE_SCOPE" in detail


def test_start_docs_authorization_reports_missing_redirect_uri_setting():
    app = create_app(
        {
            "database_path": ":memory:",
            "internal_token": "test-internal-token",
            "callback_signing_secret": "",
            "app_key": "docs-app-key",
            "app_secret": "docs-app-secret",
            "docs_read_meta_scope": "Wiki.Node.Read",
            "docs_create_folder_scope": "Document.WorkspaceDocument.Write",
            "docs_overwrite_scope": "Document.Document.Write",
            "docs_workbook_read_scope": "Document.Workbook.Read",
            "docs_workbook_write_scope": "Document.Workbook.Write",
        }
    )

    class FakeDingtalkClient:
        def build_user_authorization_url(self, *, redirect_uri: str, state: str, scope_codes: list[str]):
            return "https://example.com/auth"

    app.state.dingtalk_client = FakeDingtalkClient()
    client = TestClient(app)

    response = client.post(
        "/api/v1/internal/docs/authorizations/start",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
            },
            "capability_set": ["docs.read_meta"],
        },
    )

    assert response.status_code == 409
    assert "DINGTALK_GATEWAY_DOCS_AUTH_REDIRECT_URI" in str(response.json()["detail"])


def test_gateway_settings_accept_soulstore_docs_aliases(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv(
        "SOULSTORE_DINGTALK_DOCS_AUTH_REDIRECT_URI",
        "https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback",
    )
    monkeypatch.setenv("SOULSTORE_DINGTALK_DOCS_READ_META_SCOPE", "Wiki.Node.Read")
    monkeypatch.setenv("SOULSTORE_DINGTALK_DOCS_CREATE_FOLDER_SCOPE", "Document.WorkspaceDocument.Write")
    monkeypatch.setenv("SOULSTORE_DINGTALK_DOCS_OVERWRITE_SCOPE", "Document.Document.Write")
    monkeypatch.setenv("SOULSTORE_DINGTALK_DOCS_WORKBOOK_READ_SCOPE", "Document.Workbook.Read")
    monkeypatch.setenv("SOULSTORE_DINGTALK_DOCS_WORKBOOK_WRITE_SCOPE", "Document.Workbook.Write")

    settings = GatewaySettings()

    assert settings.docs_auth_redirect_uri == "https://gateway.example.com/api/v1/dingtalk/docs/authorizations/callback"
    assert settings.docs_read_meta_scope == "Wiki.Node.Read"
    assert settings.docs_create_folder_scope == "Document.WorkspaceDocument.Write"
    assert settings.docs_overwrite_scope == "Document.Document.Write"
    assert settings.docs_workbook_read_scope == "Document.Workbook.Read"
    assert settings.docs_workbook_write_scope == "Document.Workbook.Write"


def test_docs_resource_returns_stub_payload_when_authorized():
    client = _client()
    started = _start_docs_authorization(client)
    state = parse_qs(urlparse(started["auth_url"]).query)["state"][0]
    callback = client.get(
        "/api/v1/dingtalk/docs/authorizations/callback",
        params={"authCode": "docs-auth-code-001", "state": state},
    )
    assert callback.status_code == 200, callback.text

    response = client.get(
        "/api/v1/internal/docs/resources/doc-001",
        headers={"Authorization": "Bearer test-internal-token"},
        params={
            "soul_user_id": "user-001",
            "union_id": "union-001",
            "staff_id": "staff-001",
            "corp_id": "dingcorp-001",
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()["data"]
    assert body["resource_id"] == "doc-001"
    assert body["authorization_status"] == "granted"
    assert body["mode"] == "wiki_node"
    assert body["resource"]["node_id"] == "doc-001"
    assert body["resource"]["workspace_id"] == "workspace-001"
    assert body["resource"]["name"] == "需求评审"


def test_docs_folder_create_requires_authorization_when_missing():
    client = _client()

    response = client.post(
        "/api/v1/internal/docs/folders",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
            },
            "workspace_id": "workspace-001",
            "parent_resource_id": "parent-001",
            "name": "周会纪要",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "authorization_required"


def test_docs_folder_create_returns_created_folder_when_authorized():
    client = _client()
    started = _start_docs_authorization(client, capability_set=["docs.create_folder"])
    state = parse_qs(urlparse(started["auth_url"]).query)["state"][0]
    callback = client.get(
        "/api/v1/dingtalk/docs/authorizations/callback",
        params={"authCode": "docs-auth-code-001", "state": state},
    )
    assert callback.status_code == 200, callback.text

    response = client.post(
        "/api/v1/internal/docs/folders",
        headers={"Authorization": "Bearer test-internal-token"},
        json={
            "principal_ref": {
                "soul_user_id": "user-001",
                "union_id": "union-001",
                "staff_id": "staff-001",
                "corp_id": "dingcorp-001",
            },
            "workspace_id": "workspace-001",
            "parent_resource_id": "parent-001",
            "name": "周会纪要",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()["data"]
    assert body["authorization_status"] == "granted"
    assert body["mode"] == "knowledge_folder"
    assert body["folder"]["resource_id"] == "folder-001"
    assert body["folder"]["workspace_id"] == "workspace-001"
    assert body["folder"]["name"] == "周会纪要"
