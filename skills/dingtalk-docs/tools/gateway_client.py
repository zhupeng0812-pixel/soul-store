#!/usr/bin/env python3
"""DingTalk docs gateway HTTP client for runtime skill use."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Callable
from urllib import parse, request


ResponseOpener = Callable[[request.Request], Any]
REPO_ROOT = Path(__file__).resolve().parents[3]
SERVICE_ROOT = REPO_ROOT / "services" / "dingtalk-gateway"


def _parse_env_file(path: Path) -> dict[str, str]:
    data: dict[str, str] = {}
    if not path.exists():
        return data
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        data[key.strip()] = value.strip()
    return data


def _load_gateway_env() -> dict[str, str]:
    collected: dict[str, str] = {}
    for path in [SERVICE_ROOT / ".env", REPO_ROOT / ".env"]:
        for key, value in _parse_env_file(path).items():
            if key not in collected and value:
                collected[key] = value
    return collected


def _resolve_gateway_setting(
    explicit_value: str | None,
    primary_key: str,
    alias_key: str,
    file_values: dict[str, str],
) -> str:
    return (
        explicit_value
        or os.environ.get(primary_key)
        or os.environ.get(alias_key)
        or file_values.get(primary_key)
        or file_values.get(alias_key)
        or ""
    )


def _resolve_gateway_base_url(explicit_value: str | None, file_values: dict[str, str]) -> str:
    return (
        explicit_value
        or os.environ.get("DINGTALK_GATEWAY_INTERNAL_BASE_URL")
        or os.environ.get("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL")
        or file_values.get("DINGTALK_GATEWAY_INTERNAL_BASE_URL")
        or file_values.get("SOULSTORE_DINGTALK_GATEWAY_INTERNAL_BASE_URL")
        or os.environ.get("DINGTALK_GATEWAY_BASE_URL")
        or os.environ.get("SOULSTORE_DINGTALK_GATEWAY_BASE_URL")
        or file_values.get("DINGTALK_GATEWAY_BASE_URL")
        or file_values.get("SOULSTORE_DINGTALK_GATEWAY_BASE_URL")
        or ""
    )


class GatewayClient:
    def __init__(
        self,
        *,
        base_url: str | None = None,
        token: str | None = None,
        opener: ResponseOpener | None = None,
    ):
        file_values = _load_gateway_env()
        self.base_url = _resolve_gateway_base_url(base_url, file_values).rstrip("/")
        self.token = _resolve_gateway_setting(
            token,
            "DINGTALK_GATEWAY_INTERNAL_TOKEN",
            "SOULSTORE_DINGTALK_GATEWAY_INTERNAL_TOKEN",
            file_values,
        )
        self.opener = opener or request.urlopen
        if not self.base_url:
            raise ValueError(
                "DINGTALK_GATEWAY_INTERNAL_BASE_URL or DINGTALK_GATEWAY_BASE_URL is required"
            )
        if not self.token:
            raise ValueError("DINGTALK_GATEWAY_INTERNAL_TOKEN is required")

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        url = f"{self.base_url}{path}"
        data = None
        headers = {
            "Authorization": f"Bearer {self.token}",
            "Accept": "application/json",
        }
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = request.Request(url=url, data=data, headers=headers, method=method)
        with self.opener(req) as resp:
            raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}

    def get_authorization_status(
        self,
        *,
        soul_user_id: str,
        capability_set: list[str],
        union_id: str | None = None,
        staff_id: str | None = None,
        corp_id: str | None = None,
    ) -> dict[str, Any]:
        query = {
            "soul_user_id": soul_user_id,
            "capability_set": ",".join(capability_set),
        }
        if union_id:
            query["union_id"] = union_id
        if staff_id:
            query["staff_id"] = staff_id
        if corp_id:
            query["corp_id"] = corp_id
        return self._request("GET", f"/api/v1/internal/docs/authorizations/status?{parse.urlencode(query)}")

    def start_authorization(
        self,
        *,
        soul_user_id: str,
        capability_set: list[str],
        union_id: str | None = None,
        staff_id: str | None = None,
        corp_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "principal_ref": {
                "soul_user_id": soul_user_id,
            },
            "capability_set": capability_set,
        }
        if union_id:
            payload["principal_ref"]["union_id"] = union_id
        if staff_id:
            payload["principal_ref"]["staff_id"] = staff_id
        if corp_id:
            payload["principal_ref"]["corp_id"] = corp_id
        return self._request("POST", "/api/v1/internal/docs/authorizations/start", payload)

    def get_authorization_request(self, auth_request_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/internal/docs/authorizations/{auth_request_id}")

    def get_resource(
        self,
        *,
        resource_id: str,
        soul_user_id: str,
        union_id: str | None = None,
        staff_id: str | None = None,
        corp_id: str | None = None,
    ) -> dict[str, Any]:
        query = {"soul_user_id": soul_user_id}
        if union_id:
            query["union_id"] = union_id
        if staff_id:
            query["staff_id"] = staff_id
        if corp_id:
            query["corp_id"] = corp_id
        return self._request("GET", f"/api/v1/internal/docs/resources/{resource_id}?{parse.urlencode(query)}")

    def create_folder(
        self,
        *,
        soul_user_id: str,
        workspace_id: str,
        name: str,
        parent_resource_id: str | None = None,
        union_id: str | None = None,
        staff_id: str | None = None,
        corp_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "principal_ref": {
                "soul_user_id": soul_user_id,
            },
            "workspace_id": workspace_id,
            "name": name,
        }
        if parent_resource_id:
            payload["parent_resource_id"] = parent_resource_id
        if union_id:
            payload["principal_ref"]["union_id"] = union_id
        if staff_id:
            payload["principal_ref"]["staff_id"] = staff_id
        if corp_id:
            payload["principal_ref"]["corp_id"] = corp_id
        return self._request("POST", "/api/v1/internal/docs/folders", payload)

    def create_edit_session(
        self,
        *,
        soul_user_id: str,
        resource_id: str,
        source_content: str,
        workspace_id: str | None = None,
        resource_name: str | None = None,
        content_format: str | None = None,
        source_version: str | None = None,
        source_content_hash: str | None = None,
        change_request: str | None = None,
        union_id: str | None = None,
        staff_id: str | None = None,
        corp_id: str | None = None,
        proposed_operations: list[dict[str, Any]] | None = None,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "principal_ref": {
                "soul_user_id": soul_user_id,
            },
            "resource_id": resource_id,
            "source_content": source_content,
            "proposed_operations": proposed_operations or [],
        }
        if workspace_id:
            payload["workspace_id"] = workspace_id
        if resource_name:
            payload["resource_name"] = resource_name
        if content_format:
            payload["content_format"] = content_format
        if source_version:
            payload["source_version"] = source_version
        if source_content_hash:
            payload["source_content_hash"] = source_content_hash
        if change_request:
            payload["change_request"] = change_request
        if union_id:
            payload["principal_ref"]["union_id"] = union_id
        if staff_id:
            payload["principal_ref"]["staff_id"] = staff_id
        if corp_id:
            payload["principal_ref"]["corp_id"] = corp_id
        if trace_id:
            payload["trace_id"] = trace_id
        return self._request("POST", "/api/v1/internal/docs/edit-sessions", payload)

    def get_edit_session(self, edit_session_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/internal/docs/edit-sessions/{edit_session_id}")

    def submit_edit_result(
        self,
        *,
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
        result_resource: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "status": status,
            "executor": executor,
            "applied_operations": applied_operations or [],
        }
        if result_version:
            payload["result_version"] = result_version
        if result_content_hash:
            payload["result_content_hash"] = result_content_hash
        if result_content:
            payload["result_content"] = result_content
        if result_summary:
            payload["result_summary"] = result_summary
        if conflict_reason:
            payload["conflict_reason"] = conflict_reason
        if error_message:
            payload["error_message"] = error_message
        if result_resource:
            payload["result_resource"] = result_resource
        return self._request("POST", f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/result", payload)

    def start_edit_execution(
        self,
        *,
        edit_session_id: str,
        executor: str,
        execution_mode: str | None = None,
        executor_ref: str | None = None,
        requested_operations: list[dict[str, Any]] | None = None,
        trace_id: str | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "executor": executor,
            "requested_operations": requested_operations or [],
        }
        if execution_mode:
            payload["execution_mode"] = execution_mode
        if executor_ref:
            payload["executor_ref"] = executor_ref
        if trace_id:
            payload["trace_id"] = trace_id
        return self._request("POST", f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions", payload)

    def append_edit_execution_event(
        self,
        *,
        edit_session_id: str,
        execution_id: str,
        event_type: str,
        message: str,
        level: str | None = None,
        details: dict[str, Any] | None = None,
        operations: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "event_type": event_type,
            "message": message,
            "details": details or {},
            "operations": operations or [],
        }
        if level:
            payload["level"] = level
        return self._request(
            "POST",
            f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/events",
            payload,
        )

    def issue_edit_execution_handoff(
        self,
        *,
        edit_session_id: str,
        execution_id: str,
        handoff_mode: str | None = None,
        ttl_seconds: int | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        if handoff_mode:
            payload["handoff_mode"] = handoff_mode
        if ttl_seconds is not None:
            payload["ttl_seconds"] = int(ttl_seconds)
        return self._request(
            "POST",
            f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/handoff",
            payload,
        )

    def finish_edit_execution(
        self,
        *,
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
        payload: dict[str, Any] = {
            "status": status,
            "applied_operations": applied_operations or [],
        }
        if result_version:
            payload["result_version"] = result_version
        if result_content_hash:
            payload["result_content_hash"] = result_content_hash
        if result_content:
            payload["result_content"] = result_content
        if result_summary:
            payload["result_summary"] = result_summary
        if conflict_reason:
            payload["conflict_reason"] = conflict_reason
        if error_message:
            payload["error_message"] = error_message
        if result_resource:
            payload["result_resource"] = result_resource
        return self._request(
            "POST",
            f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/executions/{execution_id}/finish",
            payload,
        )

    def get_edit_timeline(self, edit_session_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/internal/docs/edit-sessions/{edit_session_id}/timeline")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="DingTalk docs gateway helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    get_status = subparsers.add_parser("get-auth-status")
    get_status.add_argument("--soul-user-id", required=True)
    get_status.add_argument("--capability", action="append", required=True)
    get_status.add_argument("--union-id")
    get_status.add_argument("--staff-id")
    get_status.add_argument("--corp-id")

    start_auth = subparsers.add_parser("start-auth")
    start_auth.add_argument("--soul-user-id", required=True)
    start_auth.add_argument("--capability", action="append", required=True)
    start_auth.add_argument("--union-id")
    start_auth.add_argument("--staff-id")
    start_auth.add_argument("--corp-id")

    get_request = subparsers.add_parser("get-auth-request")
    get_request.add_argument("--auth-request-id", required=True)

    get_resource = subparsers.add_parser("get-resource")
    get_resource.add_argument("--resource-id", required=True)
    get_resource.add_argument("--soul-user-id", required=True)
    get_resource.add_argument("--union-id")
    get_resource.add_argument("--staff-id")
    get_resource.add_argument("--corp-id")

    create_folder = subparsers.add_parser("create-folder")
    create_folder.add_argument("--soul-user-id", required=True)
    create_folder.add_argument("--workspace-id", required=True)
    create_folder.add_argument("--name", required=True)
    create_folder.add_argument("--parent-resource-id")
    create_folder.add_argument("--union-id")
    create_folder.add_argument("--staff-id")
    create_folder.add_argument("--corp-id")

    create_edit_session = subparsers.add_parser("create-edit-session")
    create_edit_session.add_argument("--soul-user-id", required=True)
    create_edit_session.add_argument("--resource-id", required=True)
    create_edit_session.add_argument("--source-content", required=True)
    create_edit_session.add_argument("--workspace-id")
    create_edit_session.add_argument("--resource-name")
    create_edit_session.add_argument("--content-format")
    create_edit_session.add_argument("--source-version")
    create_edit_session.add_argument("--source-content-hash")
    create_edit_session.add_argument("--change-request")
    create_edit_session.add_argument("--union-id")
    create_edit_session.add_argument("--staff-id")
    create_edit_session.add_argument("--corp-id")
    create_edit_session.add_argument("--trace-id")
    create_edit_session.add_argument(
        "--proposed-operation-json",
        action="append",
        default=[],
        help="JSON object for one proposed operation; repeat for multiple operations.",
    )

    get_edit_session = subparsers.add_parser("get-edit-session")
    get_edit_session.add_argument("--edit-session-id", required=True)

    submit_edit_result = subparsers.add_parser("submit-edit-result")
    submit_edit_result.add_argument("--edit-session-id", required=True)
    submit_edit_result.add_argument("--status", required=True)
    submit_edit_result.add_argument("--executor", required=True)
    submit_edit_result.add_argument("--result-version")
    submit_edit_result.add_argument("--result-content-hash")
    submit_edit_result.add_argument("--result-content")
    submit_edit_result.add_argument("--result-summary")
    submit_edit_result.add_argument("--conflict-reason")
    submit_edit_result.add_argument("--error-message")
    submit_edit_result.add_argument(
        "--result-resource-json",
        help="JSON object describing the resulting resource, such as a replacement document.",
    )
    submit_edit_result.add_argument(
        "--applied-operation-json",
        action="append",
        default=[],
        help="JSON object for one applied operation; repeat for multiple operations.",
    )

    start_edit_execution = subparsers.add_parser("start-edit-execution")
    start_edit_execution.add_argument("--edit-session-id", required=True)
    start_edit_execution.add_argument("--executor", required=True)
    start_edit_execution.add_argument("--execution-mode")
    start_edit_execution.add_argument("--executor-ref")
    start_edit_execution.add_argument("--trace-id")
    start_edit_execution.add_argument(
        "--requested-operation-json",
        action="append",
        default=[],
        help="JSON object for one requested operation; repeat for multiple operations.",
    )

    issue_edit_execution_handoff = subparsers.add_parser("issue-edit-execution-handoff")
    issue_edit_execution_handoff.add_argument("--edit-session-id", required=True)
    issue_edit_execution_handoff.add_argument("--execution-id", required=True)
    issue_edit_execution_handoff.add_argument("--handoff-mode")
    issue_edit_execution_handoff.add_argument("--ttl-seconds", type=int)

    append_edit_execution_event = subparsers.add_parser("append-edit-execution-event")
    append_edit_execution_event.add_argument("--edit-session-id", required=True)
    append_edit_execution_event.add_argument("--execution-id", required=True)
    append_edit_execution_event.add_argument("--event-type", required=True)
    append_edit_execution_event.add_argument("--message", required=True)
    append_edit_execution_event.add_argument("--level")
    append_edit_execution_event.add_argument(
        "--details-json",
        help="JSON object carrying event details.",
    )
    append_edit_execution_event.add_argument(
        "--operation-json",
        action="append",
        default=[],
        help="JSON object for one operation attached to the event; repeat for multiple operations.",
    )

    finish_edit_execution = subparsers.add_parser("finish-edit-execution")
    finish_edit_execution.add_argument("--edit-session-id", required=True)
    finish_edit_execution.add_argument("--execution-id", required=True)
    finish_edit_execution.add_argument("--status", required=True)
    finish_edit_execution.add_argument("--result-version")
    finish_edit_execution.add_argument("--result-content-hash")
    finish_edit_execution.add_argument("--result-content")
    finish_edit_execution.add_argument("--result-summary")
    finish_edit_execution.add_argument("--conflict-reason")
    finish_edit_execution.add_argument("--error-message")
    finish_edit_execution.add_argument(
        "--result-resource-json",
        help="JSON object describing the resulting resource, such as a replacement document.",
    )
    finish_edit_execution.add_argument(
        "--applied-operation-json",
        action="append",
        default=[],
        help="JSON object for one applied operation; repeat for multiple operations.",
    )

    get_edit_timeline = subparsers.add_parser("get-edit-timeline")
    get_edit_timeline.add_argument("--edit-session-id", required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    client = GatewayClient()
    if args.command == "get-auth-status":
        payload = client.get_authorization_status(
            soul_user_id=args.soul_user_id,
            capability_set=args.capability,
            union_id=args.union_id,
            staff_id=args.staff_id,
            corp_id=args.corp_id,
        )
    elif args.command == "start-auth":
        payload = client.start_authorization(
            soul_user_id=args.soul_user_id,
            capability_set=args.capability,
            union_id=args.union_id,
            staff_id=args.staff_id,
            corp_id=args.corp_id,
        )
    elif args.command == "get-auth-request":
        payload = client.get_authorization_request(args.auth_request_id)
    elif args.command == "get-resource":
        payload = client.get_resource(
            resource_id=args.resource_id,
            soul_user_id=args.soul_user_id,
            union_id=args.union_id,
            staff_id=args.staff_id,
            corp_id=args.corp_id,
        )
    elif args.command == "create-folder":
        payload = client.create_folder(
            soul_user_id=args.soul_user_id,
            workspace_id=args.workspace_id,
            name=args.name,
            parent_resource_id=args.parent_resource_id,
            union_id=args.union_id,
            staff_id=args.staff_id,
            corp_id=args.corp_id,
        )
    elif args.command == "create-edit-session":
        payload = client.create_edit_session(
            soul_user_id=args.soul_user_id,
            resource_id=args.resource_id,
            source_content=args.source_content,
            workspace_id=args.workspace_id,
            resource_name=args.resource_name,
            content_format=args.content_format,
            source_version=args.source_version,
            source_content_hash=args.source_content_hash,
            change_request=args.change_request,
            union_id=args.union_id,
            staff_id=args.staff_id,
            corp_id=args.corp_id,
            proposed_operations=[json.loads(item) for item in args.proposed_operation_json],
            trace_id=args.trace_id,
        )
    elif args.command == "get-edit-session":
        payload = client.get_edit_session(args.edit_session_id)
    elif args.command == "submit-edit-result":
        payload = client.submit_edit_result(
            edit_session_id=args.edit_session_id,
            status=args.status,
            executor=args.executor,
            result_version=args.result_version,
            result_content_hash=args.result_content_hash,
            result_content=args.result_content,
            result_summary=args.result_summary,
            conflict_reason=args.conflict_reason,
            error_message=args.error_message,
            applied_operations=[json.loads(item) for item in args.applied_operation_json],
            result_resource=json.loads(args.result_resource_json) if args.result_resource_json else None,
        )
    elif args.command == "start-edit-execution":
        payload = client.start_edit_execution(
            edit_session_id=args.edit_session_id,
            executor=args.executor,
            execution_mode=args.execution_mode,
            executor_ref=args.executor_ref,
            requested_operations=[json.loads(item) for item in args.requested_operation_json],
            trace_id=args.trace_id,
        )
    elif args.command == "append-edit-execution-event":
        payload = client.append_edit_execution_event(
            edit_session_id=args.edit_session_id,
            execution_id=args.execution_id,
            event_type=args.event_type,
            message=args.message,
            level=args.level,
            details=json.loads(args.details_json) if args.details_json else None,
            operations=[json.loads(item) for item in args.operation_json],
        )
    elif args.command == "issue-edit-execution-handoff":
        payload = client.issue_edit_execution_handoff(
            edit_session_id=args.edit_session_id,
            execution_id=args.execution_id,
            handoff_mode=args.handoff_mode,
            ttl_seconds=args.ttl_seconds,
        )
    elif args.command == "finish-edit-execution":
        payload = client.finish_edit_execution(
            edit_session_id=args.edit_session_id,
            execution_id=args.execution_id,
            status=args.status,
            result_version=args.result_version,
            result_content_hash=args.result_content_hash,
            result_content=args.result_content,
            result_summary=args.result_summary,
            conflict_reason=args.conflict_reason,
            error_message=args.error_message,
            applied_operations=[json.loads(item) for item in args.applied_operation_json],
            result_resource=json.loads(args.result_resource_json) if args.result_resource_json else None,
        )
    elif args.command == "get-edit-timeline":
        payload = client.get_edit_timeline(args.edit_session_id)
    else:
        raise AssertionError(f"unsupported command: {args.command}")

    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
