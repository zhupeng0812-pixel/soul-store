from __future__ import annotations

import base64
import json
from typing import Any

import httpx
from fastapi import HTTPException, status

from app.config import settings
from app.models.user import User


def _normalize_capability_set(capability_set: list[str]) -> list[str]:
    normalized = sorted({str(item).strip() for item in capability_set if str(item).strip()})
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="capability_set is required",
        )
    return normalized


def _build_principal_ref(current_user: User) -> dict[str, str]:
    external_ids = current_user.external_ids or {}
    principal_ref = {
        "soul_user_id": str(current_user.id),
    }
    union_id = str(external_ids.get("dingtalk_union_id") or "").strip()
    staff_id = str(external_ids.get("dingtalk_user_id") or "").strip()
    corp_id = str(external_ids.get("dingtalk_corp_id") or "").strip()
    if union_id:
        principal_ref["union_id"] = union_id
    if staff_id:
        principal_ref["staff_id"] = staff_id
    if corp_id:
        principal_ref["corp_id"] = corp_id
    return principal_ref


def _ensure_gateway_configured() -> tuple[str, str]:
    base_url = str(settings.dingtalk_gateway_base_url or "").strip().rstrip("/")
    internal_token = str(settings.dingtalk_gateway_internal_token or "").strip()
    if not base_url or not internal_token:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail="DingTalk docs gateway is not configured",
        )
    return base_url, internal_token


def _build_gateway_url(path: str) -> str:
    base_url = str(settings.dingtalk_gateway_base_url or "").strip().rstrip("/")
    return f"{base_url}{path}"


def _encode_handoff_payload(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, ensure_ascii=True, sort_keys=True).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _extract_gateway_error_detail(payload: Any) -> str:
    if isinstance(payload, dict):
        detail = payload.get("detail") or payload.get("message")
        if isinstance(detail, dict):
            nested = detail.get("message") or detail.get("detail") or detail.get("code")
            if nested:
                return str(nested)
        if detail:
            return str(detail)
    return str(payload or "unknown error")


async def _request_gateway(
    method: str,
    path: str,
    *,
    params: dict[str, str] | None = None,
    json_body: dict[str, Any] | None = None,
) -> dict[str, Any]:
    base_url, internal_token = _ensure_gateway_configured()
    url = f"{base_url}{path}"
    try:
        async with httpx.AsyncClient(timeout=20) as client:
            response = await client.request(
                method,
                url,
                params=params,
                json=json_body,
                headers={
                    "Authorization": f"Bearer {internal_token}",
                    "Accept": "application/json",
                },
            )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"DingTalk gateway request failed: {exc}",
        ) from exc

    try:
        payload = response.json()
    except ValueError:
        payload = {"detail": response.text}

    if response.status_code >= 400:
        raise HTTPException(
            status_code=response.status_code,
            detail=_extract_gateway_error_detail(payload),
        )
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DingTalk gateway response is invalid",
        )
    return payload


def _ensure_payload_belongs_to_user(payload: dict[str, Any], current_user: User) -> dict[str, Any]:
    data = payload.get("data")
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DingTalk gateway response is missing data",
        )
    principal_ref = data.get("principal_ref")
    if not isinstance(principal_ref, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DingTalk gateway response is missing principal_ref",
        )
    soul_user_id = str(principal_ref.get("soul_user_id") or "").strip()
    if soul_user_id != str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="docs authorization request not found",
        )
    return payload


def _ensure_docs_session_payload_belongs_to_user(
    payload: dict[str, Any],
    current_user: User,
    *,
    not_found_detail: str,
) -> dict[str, Any]:
    data = payload.get("data")
    if not isinstance(data, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DingTalk gateway response is missing data",
        )
    session_payload = data
    if "session" in data:
        session_payload = data.get("session")
    if not isinstance(session_payload, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DingTalk gateway response is missing session data",
        )
    principal_ref = session_payload.get("principal_ref")
    if not isinstance(principal_ref, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="DingTalk gateway response is missing principal_ref",
        )
    soul_user_id = str(principal_ref.get("soul_user_id") or "").strip()
    if soul_user_id != str(current_user.id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=not_found_detail,
        )
    return payload


async def start_current_user_dingtalk_docs_authorization(
    *,
    current_user: User,
    capability_set: list[str],
) -> dict[str, Any]:
    return await _request_gateway(
        "POST",
        "/api/v1/internal/docs/authorizations/start",
        json_body={
            "principal_ref": _build_principal_ref(current_user),
            "capability_set": _normalize_capability_set(capability_set),
        },
    )


async def get_current_user_dingtalk_docs_authorization_status(
    *,
    current_user: User,
    capability_set: list[str],
) -> dict[str, Any]:
    principal_ref = _build_principal_ref(current_user)
    params = {
        "soul_user_id": principal_ref["soul_user_id"],
        "capability_set": ",".join(_normalize_capability_set(capability_set)),
    }
    if principal_ref.get("union_id"):
        params["union_id"] = principal_ref["union_id"]
    if principal_ref.get("staff_id"):
        params["staff_id"] = principal_ref["staff_id"]
    if principal_ref.get("corp_id"):
        params["corp_id"] = principal_ref["corp_id"]
    return await _request_gateway(
        "GET",
        "/api/v1/internal/docs/authorizations/status",
        params=params,
    )


async def get_current_user_dingtalk_docs_authorization_request(
    *,
    current_user: User,
    auth_request_id: str,
) -> dict[str, Any]:
    payload = await _request_gateway(
        "GET",
        f"/api/v1/internal/docs/authorizations/{auth_request_id}",
    )
    return _ensure_payload_belongs_to_user(payload, current_user)


async def get_current_user_dingtalk_docs_resource(
    *,
    current_user: User,
    resource_id: str,
) -> dict[str, Any]:
    principal_ref = _build_principal_ref(current_user)
    params = {
        "soul_user_id": principal_ref["soul_user_id"],
    }
    if principal_ref.get("union_id"):
        params["union_id"] = principal_ref["union_id"]
    if principal_ref.get("staff_id"):
        params["staff_id"] = principal_ref["staff_id"]
    if principal_ref.get("corp_id"):
        params["corp_id"] = principal_ref["corp_id"]
    return await _request_gateway(
        "GET",
        f"/api/v1/internal/docs/resources/{resource_id}",
        params=params,
    )


async def create_current_user_dingtalk_docs_folder(
    *,
    current_user: User,
    workspace_id: str,
    name: str,
    parent_resource_id: str | None = None,
) -> dict[str, Any]:
    return await _request_gateway(
        "POST",
        "/api/v1/internal/docs/folders",
        json_body={
            "principal_ref": _build_principal_ref(current_user),
            "workspace_id": str(workspace_id).strip(),
            "name": str(name).strip(),
            "parent_resource_id": str(parent_resource_id).strip() if parent_resource_id else None,
        },
    )


async def create_current_user_dingtalk_docs_edit_session(
    *,
    current_user: User,
    resource_id: str,
    source_content: str,
    workspace_id: str | None = None,
    resource_name: str | None = None,
    content_format: str | None = None,
    source_version: str | None = None,
    source_content_hash: str | None = None,
    change_request: str | None = None,
    proposed_operations: list[dict[str, Any]] | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "principal_ref": _build_principal_ref(current_user),
        "resource_id": str(resource_id).strip(),
        "source_content": source_content,
        "proposed_operations": proposed_operations or [],
    }
    if workspace_id:
        payload["workspace_id"] = str(workspace_id).strip()
    if resource_name:
        payload["resource_name"] = str(resource_name).strip()
    if content_format:
        payload["content_format"] = str(content_format).strip()
    if source_version:
        payload["source_version"] = str(source_version).strip()
    if source_content_hash:
        payload["source_content_hash"] = str(source_content_hash).strip()
    if change_request:
        payload["change_request"] = change_request
    if trace_id:
        payload["trace_id"] = str(trace_id).strip()
    return await _request_gateway(
        "POST",
        "/api/v1/internal/docs/edit-sessions",
        json_body=payload,
    )


async def get_current_user_dingtalk_docs_edit_session(
    *,
    current_user: User,
    edit_session_id: str,
) -> dict[str, Any]:
    payload = await _request_gateway(
        "GET",
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}",
    )
    return _ensure_payload_belongs_to_user(payload, current_user)


async def submit_current_user_dingtalk_docs_edit_session_result(
    *,
    current_user: User,
    edit_session_id: str,
    status: str,
    executor: str,
    result_version: str | None = None,
    result_content_hash: str | None = None,
    result_content: str | None = None,
    result_summary: str | None = None,
    conflict_reason: str | None = None,
    error_message: str | None = None,
    applied_operations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": str(status).strip(),
        "executor": str(executor).strip(),
        "applied_operations": applied_operations or [],
    }
    if result_version:
        payload["result_version"] = str(result_version).strip()
    if result_content_hash:
        payload["result_content_hash"] = str(result_content_hash).strip()
    if result_content:
        payload["result_content"] = result_content
    if result_summary:
        payload["result_summary"] = result_summary
    if conflict_reason:
        payload["conflict_reason"] = str(conflict_reason).strip()
    if error_message:
        payload["error_message"] = error_message
    response = await _request_gateway(
        "POST",
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/result",
        json_body=payload,
    )
    return _ensure_payload_belongs_to_user(response, current_user)


async def start_current_user_dingtalk_docs_edit_execution(
    *,
    current_user: User,
    edit_session_id: str,
    executor: str,
    execution_mode: str,
    executor_ref: str | None = None,
    requested_operations: list[dict[str, Any]] | None = None,
    trace_id: str | None = None,
) -> dict[str, Any]:
    await get_current_user_dingtalk_docs_edit_session(
        current_user=current_user,
        edit_session_id=edit_session_id,
    )
    payload: dict[str, Any] = {
        "executor": str(executor).strip(),
        "execution_mode": str(execution_mode).strip(),
        "requested_operations": requested_operations or [],
    }
    if executor_ref:
        payload["executor_ref"] = str(executor_ref).strip()
    if trace_id:
        payload["trace_id"] = str(trace_id).strip()
    return await _request_gateway(
        "POST",
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
        json_body=payload,
    )


async def append_current_user_dingtalk_docs_edit_execution_event(
    *,
    current_user: User,
    edit_session_id: str,
    execution_id: str,
    event_type: str,
    level: str,
    message: str,
    details: dict[str, Any] | None = None,
    operations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    await get_current_user_dingtalk_docs_edit_session(
        current_user=current_user,
        edit_session_id=edit_session_id,
    )
    return await _request_gateway(
        "POST",
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/events",
        json_body={
            "event_type": str(event_type).strip(),
            "level": str(level).strip(),
            "message": str(message),
            "details": details or {},
            "operations": operations or [],
        },
    )


async def issue_current_user_dingtalk_docs_edit_execution_handoff(
    *,
    current_user: User,
    edit_session_id: str,
    execution_id: str,
    handoff_mode: str,
    ttl_seconds: int | None = None,
) -> dict[str, Any]:
    await get_current_user_dingtalk_docs_edit_session(
        current_user=current_user,
        edit_session_id=edit_session_id,
    )
    payload: dict[str, Any] = {
        "handoff_mode": str(handoff_mode).strip(),
    }
    if ttl_seconds is not None:
        payload["ttl_seconds"] = int(ttl_seconds)
    response = await _request_gateway(
        "POST",
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff",
        json_body=payload,
    )
    data = response.get("data")
    if isinstance(data, dict):
        base_path = f"/api/v1/dingtalk/docs/executor/executions/{execution_id}"
        data.setdefault("fetch_url", _build_gateway_url(base_path))
        data.setdefault("append_event_url", _build_gateway_url(f"{base_path}/events"))
        data.setdefault("finish_url", _build_gateway_url(f"{base_path}/finish"))
        data.setdefault("manifest_url", _build_gateway_url("/api/v1/dingtalk/docs/cool-app/manifest.json"))
        data.setdefault("view_url", _build_gateway_url("/api/v1/dingtalk/docs/cool-app/view.html"))
        data.setdefault(
            "script_service_url",
            _build_gateway_url("/api/v1/dingtalk/docs/cool-app/script-service.html"),
        )
        if str(data.get("launch_token") or "").strip():
            data.setdefault("launch_url", f"{data['view_url']}?launch_token={data['launch_token']}")
        else:
            fallback_launch_url = (
                f"{data['view_url']}?handoff={_encode_handoff_payload({'token': data['token'], 'fetch_url': data['fetch_url'], 'append_event_url': data['append_event_url'], 'finish_url': data['finish_url']})}"
            )
            data.setdefault("launch_url", fallback_launch_url)
        data.setdefault("debug_view_url", data["launch_url"])
    return response


async def finish_current_user_dingtalk_docs_edit_execution(
    *,
    current_user: User,
    edit_session_id: str,
    execution_id: str,
    status: str,
    result_version: str | None = None,
    result_content_hash: str | None = None,
    result_content: str | None = None,
    result_summary: str | None = None,
    conflict_reason: str | None = None,
    error_message: str | None = None,
    applied_operations: list[dict[str, Any]] | None = None,
    result_resource: dict[str, Any] | None = None,
) -> dict[str, Any]:
    await get_current_user_dingtalk_docs_edit_session(
        current_user=current_user,
        edit_session_id=edit_session_id,
    )
    payload: dict[str, Any] = {
        "status": str(status).strip(),
        "applied_operations": applied_operations or [],
    }
    if result_version:
        payload["result_version"] = str(result_version).strip()
    if result_content_hash:
        payload["result_content_hash"] = str(result_content_hash).strip()
    if result_content:
        payload["result_content"] = result_content
    if result_summary:
        payload["result_summary"] = result_summary
    if conflict_reason:
        payload["conflict_reason"] = str(conflict_reason).strip()
    if error_message:
        payload["error_message"] = error_message
    if result_resource:
        payload["result_resource"] = result_resource
    response = await _request_gateway(
        "POST",
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/finish",
        json_body=payload,
    )
    return _ensure_docs_session_payload_belongs_to_user(
        response,
        current_user,
        not_found_detail="docs edit session not found",
    )


async def get_current_user_dingtalk_docs_edit_timeline(
    *,
    current_user: User,
    edit_session_id: str,
) -> dict[str, Any]:
    payload = await _request_gateway(
        "GET",
        f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline",
    )
    return _ensure_docs_session_payload_belongs_to_user(
        payload,
        current_user,
        not_found_detail="docs edit session not found",
    )
