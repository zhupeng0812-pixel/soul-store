from __future__ import annotations

from fastapi import HTTPException, status

from app.dingtalk_client import DingtalkClient
from app.schemas import DocsFolderCreateRequest, DocsPrincipalRef
from app.store import GatewayStore


def ensure_docs_capability(
    *,
    store: GatewayStore,
    principal_ref: DocsPrincipalRef,
    capability: str,
):
    status_record = store.get_docs_authorization_status(
        principal_ref=principal_ref,
        capability_set=[capability],
    )
    if status_record.status != "granted":
        return status_record, None, False
    credential = store.get_docs_authorization_credential(
        principal_ref=principal_ref,
        capability_set=[capability],
    )
    if credential is None or credential.status != "granted" or not credential.access_token:
        return status_record, credential, False
    return status_record, credential, True


def build_docs_resource(
    *,
    store: GatewayStore,
    dingtalk_client: DingtalkClient | None,
    principal_ref: DocsPrincipalRef,
    resource_id: str,
) -> dict[str, object]:
    status_record, credential, allowed = ensure_docs_capability(
        store=store,
        principal_ref=principal_ref,
        capability="docs.read_meta",
    )
    if not allowed:
        return {
            "authorization_status": status_record.status,
            "resource_id": resource_id,
            "mode": "authorization_required",
        }
    client = _require_dingtalk_client(dingtalk_client)
    operator_id = _require_union_id(principal_ref)
    payload = client.get_wiki_node(
        node_id=resource_id,
        operator_id=operator_id,
        user_access_token=str(credential.access_token),
    )
    node = payload.get("node") if isinstance(payload.get("node"), dict) else payload
    if not isinstance(node, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DingTalk docs resource response is invalid",
        )
    return {
        "authorization_status": status_record.status,
        "resource_id": resource_id,
        "mode": "wiki_node",
        "resource": _normalize_wiki_node(node),
    }


def create_docs_folder(
    *,
    store: GatewayStore,
    dingtalk_client: DingtalkClient | None,
    body: DocsFolderCreateRequest,
) -> dict[str, object]:
    status_record, credential, allowed = ensure_docs_capability(
        store=store,
        principal_ref=body.principal_ref,
        capability="docs.create_folder",
    )
    if not allowed:
        return {
            "authorization_status": status_record.status,
            "workspace_id": body.workspace_id,
            "parent_resource_id": body.parent_resource_id,
            "mode": "authorization_required",
        }
    client = _require_dingtalk_client(dingtalk_client)
    operator_id = _require_union_id(body.principal_ref)
    created = client.create_knowledge_doc(
        workspace_id=body.workspace_id,
        operator_id=operator_id,
        name=body.name,
        doc_type="folder",
        parent_node_id=body.parent_resource_id,
        user_access_token=str(credential.access_token),
    )
    return {
        "authorization_status": status_record.status,
        "mode": "knowledge_folder",
        "folder": {
            "resource_id": str(created.get("nodeId") or ""),
            "workspace_id": str(created.get("workspaceId") or body.workspace_id),
            "name": body.name,
            "doc_key": str(created.get("docKey") or ""),
            "url": str(created.get("url") or ""),
            "parent_resource_id": body.parent_resource_id,
        },
    }


def _normalize_wiki_node(node: dict[str, object]) -> dict[str, object]:
    return {
        "node_id": str(node.get("nodeId") or ""),
        "workspace_id": str(node.get("workspaceId") or ""),
        "name": str(node.get("name") or ""),
        "type": node.get("type"),
        "category": node.get("category"),
        "extension": node.get("extension"),
        "url": node.get("url"),
        "has_children": bool(node.get("hasChildren")),
        "size": node.get("size"),
        "create_time": node.get("createTime"),
        "modified_time": node.get("modifiedTime"),
    }


def _require_dingtalk_client(dingtalk_client: DingtalkClient | None) -> DingtalkClient:
    if dingtalk_client is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="DingTalk client is not configured",
        )
    return dingtalk_client


def _require_union_id(principal_ref: DocsPrincipalRef) -> str:
    union_id = str(principal_ref.union_id or "").strip()
    if not union_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="union_id is required for DingTalk docs operations",
        )
    return union_id
