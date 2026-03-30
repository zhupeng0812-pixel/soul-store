from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, JSONResponse

from app.auth import require_internal_token, verify_callback_signature
from app.config import GatewaySettings, HealthPayload
from app.cool_app_assets import (
    build_cool_app_urls,
    compute_cool_app_version,
    build_debug_view_url,
    build_launch_view_url,
    render_script_service_html,
    render_cool_app_manifest,
    resolve_cool_app_asset,
    resolve_cool_app_dist_path,
)
from app.dingtalk_client import DingtalkClient
from app.docs_service import build_docs_resource, create_docs_folder
from app.ingest import ingest_generic_event_payload, ingest_message_payload
from app.schemas import (
    DocsAuthorizationStartRequest,
    DocsCoolAppLaunchExchangeRequest,
    DocsEditExecutionContext,
    DocsEditExecutionEventAppendRequest,
    DocsEditExecutionHandoffRequest,
    DocsEditExecutionHandoffRecord,
    DocsEditExecutionFinishRequest,
    DocsEditExecutionStartRequest,
    DocsEditSessionCreateRequest,
    DocsEditSessionResultRequest,
    DocsFolderCreateRequest,
    DocsPrincipalRef,
    ReplyMessageRequest,
    SendMessageRequest,
)
from app.store import GatewayStore
from app.workbook_executor import run_workbook_openapi_execution

router = APIRouter()


def _cool_app_no_store_headers() -> dict[str, str]:
    return {
        "Cache-Control": "no-store",
    }


def _public_base_url(request: Request, settings: GatewaySettings) -> str:
    configured = settings.base_url.strip()
    if configured:
        return configured.rstrip("/")
    return str(request.base_url).rstrip("/")


def get_settings(request: Request) -> GatewaySettings:
    return request.app.state.settings


def get_store(request: Request) -> GatewayStore:
    return request.app.state.store


def get_dingtalk_client(request: Request) -> DingtalkClient | None:
    return request.app.state.dingtalk_client


def build_dingtalk_readiness(
    settings: GatewaySettings,
    dingtalk_client: DingtalkClient | None,
) -> dict[str, object]:
    app_key_present = bool((settings.app_key or "").strip())
    app_secret_present = bool((settings.app_secret or "").strip())
    agent_id_present = bool((settings.agent_id or "").strip())
    token_probe_ok = False
    work_notice_ready = False
    error_message: str | None = None
    if app_key_present and app_secret_present and dingtalk_client is not None:
        try:
            token = dingtalk_client.get_app_access_token()
            token_probe_ok = bool(token)
        except Exception as exc:  # pragma: no cover - exercised by integration path
            error_message = str(exc)
    work_notice_ready = app_key_present and app_secret_present and agent_id_present
    readiness = {
        "credentials_present": app_key_present and app_secret_present,
        "app_key_present": app_key_present,
        "app_secret_present": app_secret_present,
        "agent_id_present": agent_id_present,
        "token_probe_ok": token_probe_ok,
        "work_notice_ready": work_notice_ready,
        "error_message": error_message,
    }
    readiness.update(settings.docs_authorization_readiness())
    return readiness


def require_internal(
    authorization: Annotated[str | None, Header()] = None,
    settings: GatewaySettings = Depends(get_settings),
) -> None:
    require_internal_token(authorization, settings)


def _parse_bearer_token(authorization: str | None) -> str:
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="missing bearer token")
    prefix = "Bearer "
    if not authorization.startswith(prefix):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid bearer token")
    token = authorization[len(prefix) :].strip()
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid bearer token")
    return token


def require_docs_execution_handoff(
    execution_id: str,
    authorization: Annotated[str | None, Header()] = None,
    store: GatewayStore = Depends(get_store),
) -> DocsEditExecutionHandoffRecord:
    handoff = store.get_active_docs_edit_execution_handoff(
        execution_id=execution_id,
        raw_token=_parse_bearer_token(authorization),
    )
    if handoff is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid docs execution handoff token")
    return handoff


def _is_session_webhook_expired_error(message: str) -> bool:
    lowered = message.lower()
    return "300001" in lowered or "session 已过期" in message or "session expired" in lowered


def _build_docs_principal_ref(
    *,
    soul_user_id: str,
    union_id: str | None = None,
    staff_id: str | None = None,
    corp_id: str | None = None,
) -> DocsPrincipalRef:
    if not soul_user_id.strip():
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="soul_user_id is required",
        )
    return DocsPrincipalRef(
        soul_user_id=soul_user_id,
        union_id=union_id,
        staff_id=staff_id,
        corp_id=corp_id,
    )


def _parse_capability_set(raw: str) -> list[str]:
    items = sorted({item.strip() for item in raw.split(",") if item.strip()})
    if not items:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="capability_set is required",
        )
    return items


def _docs_authorization_error_payload(*, status_name: str, capability: str) -> dict[str, object]:
    code = "authorization_required" if status_name == "missing" else status_name
    return {
        "code": code,
        "capability": capability,
        "message": f"DingTalk docs authorization status is {status_name}",
    }


@router.get("/healthz")
def healthz(
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    _ = store
    return HealthPayload(
        service=settings.service_name,
        version=settings.version,
        storage="ready",
        dingtalk=build_dingtalk_readiness(settings, dingtalk_client),
    )


@router.post("/api/v1/dingtalk/callbacks/messages", status_code=status.HTTP_202_ACCEPTED)
async def ingest_message_callback(
    request: Request,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
):
    raw_body = await verify_callback_signature(request, settings)
    payload = json.loads(raw_body or b"{}")
    stored, _, duplicate = ingest_message_payload(store, payload)
    return {"ok": True, "data": {"duplicate": duplicate, "event": stored.model_dump(mode="json")}}


@router.post("/api/v1/dingtalk/callbacks/events", status_code=status.HTTP_202_ACCEPTED)
async def ingest_generic_event_callback(
    request: Request,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
):
    raw_body = await verify_callback_signature(request, settings)
    payload = json.loads(raw_body or b"{}")
    stored, duplicate = ingest_generic_event_payload(store, payload)
    return {"ok": True, "data": {"duplicate": duplicate, "event": stored.model_dump(mode="json")}}


@router.get("/api/v1/internal/events", dependencies=[Depends(require_internal)])
def list_internal_events(
    store: GatewayStore = Depends(get_store),
    status_filter: str | None = None,
    event_type: str | None = None,
    source: str | None = None,
    limit: int = 20,
):
    items = store.list_events(status=status_filter, event_type=event_type, source=source, limit=limit)
    return {"ok": True, "data": {"items": [item.model_dump(mode="json") for item in items]}}


@router.get("/api/v1/internal/dingtalk/verify-config", dependencies=[Depends(require_internal)])
def verify_internal_dingtalk_config(
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    readiness = build_dingtalk_readiness(settings, dingtalk_client)
    return {
        "ok": True,
        "data": {
            "app_key_present": readiness["app_key_present"],
            "app_secret_present": readiness["app_secret_present"],
            "agent_id_present": readiness["agent_id_present"],
            "token_probe_ok": readiness["token_probe_ok"],
            "work_notice_ready": readiness["work_notice_ready"],
            "docs_auth_redirect_uri_present": readiness["docs_auth_redirect_uri_present"],
            "docs_read_meta_scope_present": readiness["docs_read_meta_scope_present"],
            "docs_create_folder_scope_present": readiness["docs_create_folder_scope_present"],
            "docs_overwrite_scope_present": readiness["docs_overwrite_scope_present"],
            "docs_workbook_read_scope_present": readiness["docs_workbook_read_scope_present"],
            "docs_workbook_write_scope_present": readiness["docs_workbook_write_scope_present"],
            "docs_auth_ready": readiness["docs_auth_ready"],
            "error_message": readiness["error_message"],
        },
    }


@router.post("/api/v1/internal/docs/authorizations/start", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_internal)])
def start_docs_authorization(
    body: DocsAuthorizationStartRequest,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    if dingtalk_client is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="DingTalk client is not configured",
        )
    try:
        redirect_uri = settings.require_docs_auth_redirect_uri()
        scope_codes = settings.docs_scope_codes_for_capabilities(body.capability_set)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    state_token = f"docauthstate-{uuid4().hex}"
    auth_url = dingtalk_client.build_user_authorization_url(
        redirect_uri=redirect_uri,
        state=state_token,
        scope_codes=scope_codes,
    )
    request_record = store.create_docs_authorization_request(
        principal_ref=body.principal_ref,
        capability_set=body.capability_set,
        scope_codes=scope_codes,
        auth_url=auth_url,
        state_token=state_token,
        expires_at=datetime.now(UTC) + timedelta(seconds=settings.docs_auth_request_ttl_seconds),
    )
    return {"ok": True, "data": request_record.model_dump(mode="json")}


@router.get("/api/v1/internal/docs/authorizations/status", dependencies=[Depends(require_internal)])
def get_docs_authorization_status(
    soul_user_id: str,
    capability_set: str,
    union_id: str | None = None,
    staff_id: str | None = None,
    corp_id: str | None = None,
    store: GatewayStore = Depends(get_store),
):
    principal_ref = _build_docs_principal_ref(
        soul_user_id=soul_user_id,
        union_id=union_id,
        staff_id=staff_id,
        corp_id=corp_id,
    )
    status_record = store.get_docs_authorization_status(
        principal_ref=principal_ref,
        capability_set=_parse_capability_set(capability_set),
    )
    return {"ok": True, "data": status_record.model_dump(mode="json")}


@router.get("/api/v1/internal/docs/authorizations/{auth_request_id}", dependencies=[Depends(require_internal)])
def get_docs_authorization_request(
    auth_request_id: str,
    store: GatewayStore = Depends(get_store),
):
    request_record = store.get_docs_authorization_request(auth_request_id)
    if request_record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs authorization request not found")
    return {"ok": True, "data": request_record.model_dump(mode="json")}


@router.get("/api/v1/dingtalk/docs/authorizations/callback")
def complete_docs_authorization_callback(
    state: str,
    authCode: str | None = None,
    error: str | None = None,
    store: GatewayStore = Depends(get_store),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    request_record = store.get_docs_authorization_request_by_state(state)
    if request_record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs authorization request not found")
    if request_record.expires_at <= datetime.now(UTC):
        store.complete_docs_authorization_request(
            auth_request_id=request_record.auth_request_id,
            status="expired",
            error_message="docs authorization request expired",
        )
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="docs authorization request expired")
    if error:
        store.complete_docs_authorization_request(
            auth_request_id=request_record.auth_request_id,
            status="revoked",
            error_message=error,
        )
        return Response(content="Docs authorization failed", media_type="text/plain")
    if not authCode or dingtalk_client is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="authCode is required")
    token_data = dingtalk_client.exchange_user_access_token(authCode)
    expires_in = token_data.get("expireIn") or token_data.get("expiresIn") or token_data.get("expires_in") or 3600
    expires_at = datetime.now(UTC) + timedelta(seconds=int(expires_in))
    authorization = store.upsert_docs_authorization(
        principal_ref=request_record.principal_ref,
        capability_set=request_record.capability_set,
        scope_codes=request_record.scope_codes,
        access_token=str(token_data.get("accessToken") or token_data.get("access_token") or ""),
        refresh_token=str(token_data.get("refreshToken") or token_data.get("refresh_token") or ""),
        expires_at=expires_at,
        corp_id=str(token_data.get("corpId") or request_record.principal_ref.corp_id or "") or None,
        status="granted",
    )
    store.complete_docs_authorization_request(
        auth_request_id=request_record.auth_request_id,
        status="granted",
        authorization_id=authorization.authorization_id,
    )
    return Response(content="Docs authorization completed", media_type="text/plain")


@router.get("/api/v1/internal/events/{event_id}", dependencies=[Depends(require_internal)])
def get_internal_event(event_id: str, store: GatewayStore = Depends(get_store)):
    event = store.get_event(event_id)
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="event not found")
    return {"ok": True, "data": event.model_dump(mode="json")}


@router.post("/api/v1/internal/events/{event_id}/ack", dependencies=[Depends(require_internal)])
def ack_internal_event(event_id: str, store: GatewayStore = Depends(get_store)):
    event = store.update_event_status(event_id, "acknowledged", "event_acknowledged")
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="event not found")
    return {"ok": True, "data": {"event_id": event.event_id, "status": event.status}}


@router.post("/api/v1/internal/events/{event_id}/replay", dependencies=[Depends(require_internal)])
def replay_internal_event(event_id: str, store: GatewayStore = Depends(get_store)):
    event = store.update_event_status(event_id, "received", "event_replayed")
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="event not found")
    return {"ok": True, "data": {"event_id": event.event_id, "status": event.status}}


@router.get("/api/v1/internal/messages/{message_id}/context", dependencies=[Depends(require_internal)])
def get_internal_message_context(message_id: str, store: GatewayStore = Depends(get_store)):
    message = store.get_message_context(message_id)
    if message is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="message not found")
    return {"ok": True, "data": message.model_dump(mode="json")}


@router.get("/api/v1/internal/docs/resources/{resource_id}", dependencies=[Depends(require_internal)])
def get_docs_resource(
    resource_id: str,
    soul_user_id: str,
    union_id: str | None = None,
    staff_id: str | None = None,
    corp_id: str | None = None,
    store: GatewayStore = Depends(get_store),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    principal_ref = _build_docs_principal_ref(
        soul_user_id=soul_user_id,
        union_id=union_id,
        staff_id=staff_id,
        corp_id=corp_id,
    )
    payload = build_docs_resource(
        store=store,
        dingtalk_client=dingtalk_client,
        principal_ref=principal_ref,
        resource_id=resource_id,
    )
    if payload["mode"] == "authorization_required":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=_docs_authorization_error_payload(
                status_name=str(payload["authorization_status"]),
                capability="docs.read_meta",
            ),
        )
    return {"ok": True, "data": payload}


@router.post("/api/v1/internal/docs/folders", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_internal)])
def create_docs_folder_route(
    body: DocsFolderCreateRequest,
    store: GatewayStore = Depends(get_store),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    payload = create_docs_folder(
        store=store,
        dingtalk_client=dingtalk_client,
        body=body,
    )
    if payload["mode"] == "authorization_required":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=_docs_authorization_error_payload(
                status_name=str(payload["authorization_status"]),
                capability="docs.create_folder",
            ),
        )
    return {"ok": True, "data": payload}


@router.post("/api/v1/internal/docs/edit-sessions", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_internal)])
def create_docs_edit_session_route(
    body: DocsEditSessionCreateRequest,
    store: GatewayStore = Depends(get_store),
):
    authorization = store.get_docs_authorization_status(
        principal_ref=body.principal_ref,
        capability_set=["docs.overwrite"],
    )
    if authorization.status != "granted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=_docs_authorization_error_payload(
                status_name=str(authorization.status),
                capability="docs.overwrite",
            ),
        )
    session = store.create_docs_edit_session(
        principal_ref=body.principal_ref,
        resource_id=body.resource_id,
        workspace_id=body.workspace_id,
        resource_name=body.resource_name,
        content_format=body.content_format,
        source_version=body.source_version,
        source_content_hash=body.source_content_hash,
        source_content=body.source_content,
        change_request=body.change_request,
        proposed_operations=body.proposed_operations,
        trace_id=body.trace_id,
    )
    return {"ok": True, "data": session.model_dump(mode="json")}


@router.get("/api/v1/internal/docs/edit-sessions/{edit_session_id}", dependencies=[Depends(require_internal)])
def get_docs_edit_session_route(
    edit_session_id: str,
    store: GatewayStore = Depends(get_store),
):
    session = store.get_docs_edit_session(edit_session_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit session not found")
    return {"ok": True, "data": session.model_dump(mode="json")}


@router.post(
    "/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_internal)],
)
def start_docs_edit_execution_route(
    edit_session_id: str,
    body: DocsEditExecutionStartRequest,
    store: GatewayStore = Depends(get_store),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    execution = store.start_docs_edit_execution(
        edit_session_id=edit_session_id,
        executor=body.executor,
        execution_mode=body.execution_mode,
        executor_ref=body.executor_ref,
        requested_operations=body.requested_operations,
        trace_id=body.trace_id,
    )
    if execution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit session not found")
    if body.execution_mode == "dingtalk_workbook_openapi":
        execution_detail = run_workbook_openapi_execution(
            store=store,
            dingtalk_client=dingtalk_client,
            edit_session_id=edit_session_id,
            execution_id=execution.execution_id,
        )
        if execution_detail is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
        return {"ok": True, "data": execution_detail.model_dump(mode="json")}
    return {"ok": True, "data": execution.model_dump(mode="json")}


@router.post(
    "/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_internal)],
)
def create_docs_edit_execution_handoff_route(
    edit_session_id: str,
    execution_id: str,
    body: DocsEditExecutionHandoffRequest,
    request: Request,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
):
    handoff = store.create_docs_edit_execution_handoff(
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        handoff_mode=body.handoff_mode,
        ttl_seconds=body.ttl_seconds or settings.docs_execution_handoff_ttl_seconds,
    )
    if handoff is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
    data = handoff.model_dump(mode="json")
    public_base_url = _public_base_url(request, settings)
    cool_app_version = compute_cool_app_version(resolve_cool_app_dist_path(settings))
    base_path = f"/api/v1/dingtalk/docs/executor/executions/{execution_id}"
    data["fetch_url"] = f"{public_base_url}{base_path}"
    data["append_event_url"] = f"{public_base_url}{base_path}/events"
    data["finish_url"] = f"{public_base_url}{base_path}/finish"
    data["run_url"] = f"{public_base_url}{base_path}/run-workbook-openapi"
    data.update(build_cool_app_urls(public_base_url, version=cool_app_version))
    handoff_payload = {
        "handoff_id": data["handoff_id"],
        "edit_session_id": data["edit_session_id"],
        "execution_id": data["execution_id"],
        "handoff_mode": data["handoff_mode"],
        "token": data["token"],
        "fetch_url": data["fetch_url"],
        "append_event_url": data["append_event_url"],
        "finish_url": data["finish_url"],
        "run_url": data["run_url"],
    }
    legacy_debug_view_url = build_debug_view_url(
        public_base_url,
        handoff_payload,
        version=cool_app_version,
    )
    launch = store.create_docs_edit_execution_launch(
        handoff_id=handoff.handoff_id,
        execution_id=execution_id,
        payload=handoff_payload,
        ttl_seconds=settings.docs_execution_launch_ttl_seconds,
    )
    if launch is not None and launch.token:
        data["launch_token"] = launch.token
        data["launch_url"] = build_launch_view_url(
            public_base_url,
            launch.token,
            version=cool_app_version,
        )
        data["debug_view_url"] = data["launch_url"]
    else:
        data["debug_view_url"] = legacy_debug_view_url
    return {"ok": True, "data": data}


@router.get("/api/v1/dingtalk/docs/cool-app/manifest.json")
def get_docs_cool_app_manifest_route(
    request: Request,
    settings: GatewaySettings = Depends(get_settings),
):
    dist_path = resolve_cool_app_dist_path(settings)
    cool_app_version = compute_cool_app_version(dist_path)
    return JSONResponse(
        render_cool_app_manifest(_public_base_url(request, settings), version=cool_app_version),
        headers=_cool_app_no_store_headers(),
    )


@router.post("/api/v1/dingtalk/docs/cool-app/launches/exchange")
def exchange_docs_cool_app_launch_route(
    body: DocsCoolAppLaunchExchangeRequest,
    store: GatewayStore = Depends(get_store),
):
    result = store.exchange_docs_edit_execution_launch(body.launch_token)
    if result is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid docs execution launch token")
    _, payload = result
    return {"ok": True, "data": payload}


@router.post("/api/v1/dingtalk/docs/cool-app/diagnostics", status_code=status.HTTP_202_ACCEPTED)
async def ingest_docs_cool_app_diagnostic_route(
    request: Request,
    store: GatewayStore = Depends(get_store),
):
    try:
        payload = await request.json()
    except Exception:
        payload = {}
    if not isinstance(payload, dict):
        payload = {"raw_payload": payload}
    store.append_audit(
        action="docs_cool_app_runtime_diagnostic",
        details=payload,
    )
    return {"ok": True}


@router.get("/api/v1/dingtalk/docs/cool-app/view.html")
def get_docs_cool_app_view_route(
    settings: GatewaySettings = Depends(get_settings),
):
    dist_path = resolve_cool_app_dist_path(settings)
    asset_path = resolve_cool_app_asset(dist_path, "view.html")
    return FileResponse(asset_path, media_type="text/html", headers=_cool_app_no_store_headers())


@router.get("/api/v1/dingtalk/docs/cool-app/script-service.html")
def get_docs_cool_app_script_service_route(
    request: Request,
    settings: GatewaySettings = Depends(get_settings),
):
    dist_path = resolve_cool_app_dist_path(settings)
    return render_script_service_html(dist_path, public_base_url=_public_base_url(request, settings))


@router.get("/api/v1/dingtalk/docs/cool-app/assets/{asset_path:path}")
def get_docs_cool_app_asset_route(
    asset_path: str,
    settings: GatewaySettings = Depends(get_settings),
):
    dist_path = resolve_cool_app_dist_path(settings)
    target_path = resolve_cool_app_asset(dist_path, f"assets/{asset_path}")
    return FileResponse(target_path, headers=_cool_app_no_store_headers())


@router.get("/api/v1/dingtalk/docs/executor/executions/{execution_id}")
def get_docs_executor_execution_context_route(
    execution_id: str,
    handoff: DocsEditExecutionHandoffRecord = Depends(require_docs_execution_handoff),
    store: GatewayStore = Depends(get_store),
):
    session = store.get_docs_edit_session(handoff.edit_session_id)
    execution = store.get_docs_edit_execution_detail(execution_id)
    if session is None or execution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
    context = DocsEditExecutionContext(handoff=handoff, session=session, execution=execution)
    return {"ok": True, "data": context.model_dump(mode="json")}


@router.post("/api/v1/dingtalk/docs/executor/executions/{execution_id}/run-workbook-openapi")
def run_docs_executor_workbook_openapi_route(
    execution_id: str,
    handoff: DocsEditExecutionHandoffRecord = Depends(require_docs_execution_handoff),
    store: GatewayStore = Depends(get_store),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    execution = store.get_docs_edit_execution_detail(execution_id)
    if execution is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
    if execution.status != "running":
        return {"ok": True, "data": execution.model_dump(mode="json")}

    execution_detail = run_workbook_openapi_execution(
        store=store,
        dingtalk_client=dingtalk_client,
        edit_session_id=handoff.edit_session_id,
        execution_id=execution_id,
    )
    if execution_detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
    return {"ok": True, "data": execution_detail.model_dump(mode="json")}


@router.post(
    "/api/v1/dingtalk/docs/executor/executions/{execution_id}/events",
    status_code=status.HTTP_201_CREATED,
)
def append_docs_executor_execution_event_route(
    execution_id: str,
    body: DocsEditExecutionEventAppendRequest,
    handoff: DocsEditExecutionHandoffRecord = Depends(require_docs_execution_handoff),
    store: GatewayStore = Depends(get_store),
):
    event = store.append_docs_edit_execution_event(
        edit_session_id=handoff.edit_session_id,
        execution_id=execution_id,
        event_type=body.event_type,
        level=body.level,
        message=body.message,
        details=body.details,
        operations=body.operations,
    )
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
    return {"ok": True, "data": event.model_dump(mode="json")}


@router.post("/api/v1/dingtalk/docs/executor/executions/{execution_id}/finish")
def finish_docs_executor_execution_route(
    execution_id: str,
    body: DocsEditExecutionFinishRequest,
    handoff: DocsEditExecutionHandoffRecord = Depends(require_docs_execution_handoff),
    store: GatewayStore = Depends(get_store),
):
    result = store.finish_docs_edit_execution(
        edit_session_id=handoff.edit_session_id,
        execution_id=execution_id,
        status=body.status,
        result_version=body.result_version,
        result_content_hash=body.result_content_hash,
        result_content=body.result_content,
        result_summary=body.result_summary,
        conflict_reason=body.conflict_reason,
        error_message=body.error_message,
        applied_operations=body.applied_operations,
        result_resource=body.result_resource,
    )
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
    store.complete_docs_edit_execution_handoff(handoff.handoff_id)
    session, execution = result
    return {
        "ok": True,
        "data": {
            "session": session.model_dump(mode="json"),
            "execution": execution.model_dump(mode="json"),
        },
    }


@router.post(
    "/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/events",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_internal)],
)
def append_docs_edit_execution_event_route(
    edit_session_id: str,
    execution_id: str,
    body: DocsEditExecutionEventAppendRequest,
    store: GatewayStore = Depends(get_store),
):
    event = store.append_docs_edit_execution_event(
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        event_type=body.event_type,
        level=body.level,
        message=body.message,
        details=body.details,
        operations=body.operations,
    )
    if event is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
    return {"ok": True, "data": event.model_dump(mode="json")}


@router.post(
    "/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/finish",
    dependencies=[Depends(require_internal)],
)
def finish_docs_edit_execution_route(
    edit_session_id: str,
    execution_id: str,
    body: DocsEditExecutionFinishRequest,
    store: GatewayStore = Depends(get_store),
):
    result = store.finish_docs_edit_execution(
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        status=body.status,
        result_version=body.result_version,
        result_content_hash=body.result_content_hash,
        result_content=body.result_content,
        result_summary=body.result_summary,
        conflict_reason=body.conflict_reason,
        error_message=body.error_message,
        applied_operations=body.applied_operations,
        result_resource=body.result_resource,
    )
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit execution not found")
    session, execution = result
    return {
        "ok": True,
        "data": {
            "session": session.model_dump(mode="json"),
            "execution": execution.model_dump(mode="json"),
        },
    }


@router.get("/api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline", dependencies=[Depends(require_internal)])
def get_docs_edit_timeline_route(
    edit_session_id: str,
    store: GatewayStore = Depends(get_store),
):
    timeline = store.get_docs_edit_timeline(edit_session_id)
    if timeline is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit session not found")
    return {"ok": True, "data": timeline.model_dump(mode="json")}


@router.post("/api/v1/internal/docs/edit-sessions/{edit_session_id}/result", dependencies=[Depends(require_internal)])
def complete_docs_edit_session_route(
    edit_session_id: str,
    body: DocsEditSessionResultRequest,
    store: GatewayStore = Depends(get_store),
):
    session = store.complete_docs_edit_session(
        edit_session_id=edit_session_id,
        status=body.status,
        executor=body.executor,
        result_version=body.result_version,
        result_content_hash=body.result_content_hash,
        result_content=body.result_content,
        result_summary=body.result_summary,
        conflict_reason=body.conflict_reason,
        error_message=body.error_message,
        applied_operations=body.applied_operations,
        result_resource=body.result_resource,
    )
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="docs edit session not found")
    return {"ok": True, "data": session.model_dump(mode="json")}


@router.post("/api/v1/internal/messages/send", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_internal)])
def send_internal_message(
    body: SendMessageRequest,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    delivery: dict[str, object] = {"mode": "local_stub"}
    if body.user_ref.staff_id and (settings.agent_id or "").strip() and dingtalk_client is not None:
        delivery_result = dingtalk_client.send_work_notice(
            user_ids=[body.user_ref.staff_id],
            text=body.text,
        )
        delivery = {
            "mode": "work_notice",
            "user_ids": [body.user_ref.staff_id],
            "result": delivery_result,
        }
    message = store.create_outbound_message(
        conversation_ref=body.conversation_ref,
        text=body.text,
        trace_id=body.trace_id,
        inherited_user_ref=body.user_ref,
        delivery=delivery,
    )
    return {"ok": True, "data": message.model_dump(mode="json")}


@router.post("/api/v1/internal/messages/reply", status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_internal)])
def reply_internal_message(
    body: ReplyMessageRequest,
    store: GatewayStore = Depends(get_store),
    settings: GatewaySettings = Depends(get_settings),
    dingtalk_client: DingtalkClient | None = Depends(get_dingtalk_client),
):
    parent = store.get_message_context(body.in_reply_to)
    if parent is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="parent message not found")
    raw_parent = parent.body.get("raw") if isinstance(parent.body.get("raw"), dict) else {}
    session_webhook = raw_parent.get("sessionWebhook") or raw_parent.get("session_webhook")
    delivery: dict[str, object] = {"mode": "local_stub"}
    if session_webhook and dingtalk_client is not None:
        try:
            delivery_result = dingtalk_client.reply_via_session_webhook(
                session_webhook=str(session_webhook),
                text=body.text,
                staff_id=parent.user_ref.staff_id,
            )
            delivery = {
                "mode": "session_webhook",
                "session_webhook_present": True,
                "result": delivery_result,
            }
        except ValueError as exc:
            if (
                _is_session_webhook_expired_error(str(exc))
                and parent.user_ref.staff_id
                and (settings.agent_id or "").strip()
            ):
                try:
                    delivery_result = dingtalk_client.send_work_notice(
                        user_ids=[parent.user_ref.staff_id],
                        text=body.text,
                    )
                except ValueError as send_exc:
                    raise HTTPException(
                        status_code=status.HTTP_502_BAD_GATEWAY,
                        detail=str(send_exc),
                    ) from send_exc
                delivery = {
                    "mode": "work_notice_fallback",
                    "session_webhook_present": True,
                    "fallback_from": "session_webhook",
                    "fallback_reason": str(exc),
                    "user_ids": [parent.user_ref.staff_id],
                    "result": delivery_result,
                }
            else:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=str(exc),
                ) from exc
    message = store.create_outbound_message(
        conversation_ref=parent.conversation_ref,
        text=body.text,
        trace_id=body.trace_id,
        in_reply_to=body.in_reply_to,
        inherited_user_ref=parent.user_ref,
        delivery=delivery,
    )
    return {"ok": True, "data": message.model_dump(mode="json")}
