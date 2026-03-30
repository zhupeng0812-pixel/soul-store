from __future__ import annotations

from typing import Any

from app.dingtalk_client import DingtalkClient
from app.schemas import DocsEditOperation, DocsEditResultResource, DocsEditSessionRecord
from app.store import GatewayStore


def run_workbook_openapi_execution(
    *,
    store: GatewayStore,
    dingtalk_client: DingtalkClient | None,
    edit_session_id: str,
    execution_id: str,
):
    session = store.get_docs_edit_session(edit_session_id)
    execution = store.get_docs_edit_execution_detail(execution_id)
    if session is None or execution is None:
        return None

    operations = execution.requested_operations or session.proposed_operations
    applied_operations: list[DocsEditOperation] = []
    try:
        client = _require_dingtalk_client(dingtalk_client)
        _require_workbook_authorization(store, session)
        app_access_token = client.get_app_access_token()
        workbook_id = str(session.resource_id or "").strip()
        if not workbook_id:
            raise ValueError("workbook resource_id is required")
        if str(session.content_format or "").strip() != "dingtalk_workbook":
            raise ValueError("server-side workbook execution requires dingtalk_workbook content_format")

        store.append_docs_edit_execution_event(
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            event_type="execution_context_loaded",
            level="info",
            message="Loaded workbook execution context",
            details={
                "workbook_id": workbook_id,
                "operation_count": len(operations),
                "content_format": session.content_format,
            },
            operations=[],
        )

        operator_id, sheets = _load_workbook_sheets(
            client=client,
            session=session,
            workbook_id=workbook_id,
            app_access_token=app_access_token,
        )
        sheet_map = _build_sheet_map(sheets)

        for operation in operations:
            outcome = _apply_operation(
                client=client,
                store=store,
                session=session,
                edit_session_id=edit_session_id,
                execution_id=execution_id,
                workbook_id=workbook_id,
                operator_id=operator_id,
                app_access_token=app_access_token,
                sheet_map=sheet_map,
                operation=operation,
            )
            if outcome["status"] == "conflicted":
                finished = store.finish_docs_edit_execution(
                    edit_session_id=edit_session_id,
                    execution_id=execution_id,
                    status="conflicted",
                    result_summary=str(outcome["message"]),
                    conflict_reason=str(outcome["conflict_reason"]),
                    applied_operations=applied_operations,
                    result_resource=_build_result_resource(session),
                )
                if finished is None:
                    return None
                _, execution_detail = finished
                return execution_detail
            applied_operations.append(operation)

        finished = store.finish_docs_edit_execution(
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            status="applied",
            result_summary=f"Applied {len(applied_operations)} workbook operation(s)",
            applied_operations=applied_operations,
            result_resource=_build_result_resource(session),
        )
        if finished is None:
            return None
        _, execution_detail = finished
        return execution_detail
    except Exception as exc:
        store.append_docs_edit_execution_event(
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            event_type="execution_failed",
            level="error",
            message=str(exc),
            details={},
            operations=[],
        )
        finished = store.finish_docs_edit_execution(
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            status="failed",
            result_summary="Workbook execution failed",
            error_message=str(exc),
            applied_operations=applied_operations,
            result_resource=_build_result_resource(session),
        )
        if finished is None:
            return None
        _, execution_detail = finished
        return execution_detail


def _apply_operation(
    *,
    client: DingtalkClient,
    store: GatewayStore,
    session: DocsEditSessionRecord,
    edit_session_id: str,
    execution_id: str,
    workbook_id: str,
    operator_id: str,
    app_access_token: str,
    sheet_map: dict[str, dict[str, Any]],
    operation: DocsEditOperation,
) -> dict[str, str]:
    sheet_name = str(operation.sheet or "").strip()
    sheet = sheet_map.get(sheet_name)
    if sheet is None:
        message = f"Workbook sheet not found: {sheet_name}"
        store.append_docs_edit_execution_event(
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            event_type="conflict_detected",
            level="warning",
            message=message,
            details={"conflict_reason": "sheet_not_found", "sheet": sheet_name},
            operations=[operation],
        )
        return {
            "status": "conflicted",
            "conflict_reason": "sheet_not_found",
            "message": message,
        }

    sheet_id = str(sheet["id"])
    store.append_docs_edit_execution_event(
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        event_type="sheet_resolved",
        level="info",
        message=f"Resolved workbook sheet {sheet_name}",
        details={"sheet": sheet_name, "sheet_id": sheet_id},
        operations=[operation],
    )

    if operation.op == "append_rows":
        return _apply_append_rows(
            client=client,
            store=store,
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            workbook_id=workbook_id,
            sheet_id=sheet_id,
            operator_id=operator_id,
            app_access_token=app_access_token,
            operation=operation,
        )

    if operation.op == "replace_range_values":
        return _apply_replace_range_values(
            client=client,
            store=store,
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            workbook_id=workbook_id,
            sheet_id=sheet_id,
            operator_id=operator_id,
            app_access_token=app_access_token,
            operation=operation,
        )

    raise ValueError(f"unsupported workbook operation: {operation.op}")


def _apply_append_rows(
    *,
    client: DingtalkClient,
    store: GatewayStore,
    edit_session_id: str,
    execution_id: str,
    workbook_id: str,
    sheet_id: str,
    operator_id: str,
    app_access_token: str,
    operation: DocsEditOperation,
) -> dict[str, str]:
    header = operation.header or []
    rows = operation.rows or []
    if not header:
        raise ValueError("append_rows requires header")
    if not rows:
        raise ValueError("append_rows requires rows")
    if any(len(row) != len(header) for row in rows):
        message = "append_rows row width does not match header width"
        store.append_docs_edit_execution_event(
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            event_type="conflict_detected",
            level="warning",
            message=message,
            details={"conflict_reason": "column_count_mismatch", "sheet": operation.sheet},
            operations=[operation],
        )
        return {
            "status": "conflicted",
            "conflict_reason": "column_count_mismatch",
            "message": message,
        }

    header_range = f"A1:{_column_label(len(header))}1"
    header_payload = client.get_workbook_range(
        workbook_id=workbook_id,
        sheet_id=sheet_id,
        range_address=header_range,
        operator_id=operator_id,
        app_access_token=app_access_token,
        select=["values"],
    )
    observed_header = header_payload.get("values")
    if observed_header != [header]:
        message = "sheet header does not match expected header"
        store.append_docs_edit_execution_event(
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            event_type="conflict_detected",
            level="warning",
            message=message,
            details={
                "conflict_reason": "header_mismatch",
                "sheet": operation.sheet,
                "range": header_range,
                "observed_header": observed_header,
            },
            operations=[operation],
        )
        return {
            "status": "conflicted",
            "conflict_reason": "header_mismatch",
            "message": message,
        }

    sheet_payload = client.get_workbook_sheet(
        workbook_id=workbook_id,
        sheet_id=sheet_id,
        operator_id=operator_id,
        app_access_token=app_access_token,
    )
    start_row = max(int(sheet_payload.get("lastNonEmptyRow") or 0), 1) + 1
    client.insert_workbook_rows(
        workbook_id=workbook_id,
        sheet_id=sheet_id,
        operator_id=operator_id,
        app_access_token=app_access_token,
        row=start_row,
        row_count=len(rows),
    )
    target_range = f"A{start_row}:{_column_label(len(header))}{start_row + len(rows) - 1}"
    client.update_workbook_range(
        workbook_id=workbook_id,
        sheet_id=sheet_id,
        range_address=target_range,
        operator_id=operator_id,
        app_access_token=app_access_token,
        values=rows,
    )
    store.append_docs_edit_execution_event(
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        event_type="operation_applied",
        level="info",
        message=f"Appended {len(rows)} row(s) to {operation.sheet}",
        details={"sheet": operation.sheet, "range": target_range},
        operations=[operation],
    )
    return {"status": "applied", "message": f"Appended {len(rows)} row(s) to {operation.sheet}"}


def _apply_replace_range_values(
    *,
    client: DingtalkClient,
    store: GatewayStore,
    edit_session_id: str,
    execution_id: str,
    workbook_id: str,
    sheet_id: str,
    operator_id: str,
    app_access_token: str,
    operation: DocsEditOperation,
) -> dict[str, str]:
    if not operation.range:
        raise ValueError("replace_range_values requires range")
    expected_values = operation.expected_values or []
    values = operation.values or []
    current_payload = client.get_workbook_range(
        workbook_id=workbook_id,
        sheet_id=sheet_id,
        range_address=operation.range,
        operator_id=operator_id,
        app_access_token=app_access_token,
        select=["values"],
    )
    observed_values = current_payload.get("values")
    if observed_values != expected_values:
        message = "range values changed before apply"
        store.append_docs_edit_execution_event(
            edit_session_id=edit_session_id,
            execution_id=execution_id,
            event_type="conflict_detected",
            level="warning",
            message=message,
            details={
                "conflict_reason": "stale_values",
                "sheet": operation.sheet,
                "range": operation.range,
                "observed_values": observed_values,
            },
            operations=[operation],
        )
        return {
            "status": "conflicted",
            "conflict_reason": "stale_values",
            "message": message,
        }

    client.update_workbook_range(
        workbook_id=workbook_id,
        sheet_id=sheet_id,
        range_address=operation.range,
        operator_id=operator_id,
        app_access_token=app_access_token,
        values=values,
    )
    store.append_docs_edit_execution_event(
        edit_session_id=edit_session_id,
        execution_id=execution_id,
        event_type="operation_applied",
        level="info",
        message=f"Updated range {operation.range} on {operation.sheet}",
        details={"sheet": operation.sheet, "range": operation.range},
        operations=[operation],
    )
    return {"status": "applied", "message": f"Updated range {operation.range} on {operation.sheet}"}


def _build_sheet_map(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    sheets = payload.get("value")
    if not isinstance(sheets, list):
        raise ValueError("DingTalk workbook sheets response is invalid")
    return {
        str(item.get("name") or "").strip(): item
        for item in sheets
        if isinstance(item, dict) and str(item.get("name") or "").strip()
    }


def _build_result_resource(session: DocsEditSessionRecord) -> DocsEditResultResource:
    return DocsEditResultResource(
        resource_id=session.resource_id,
        resource_type="dingtalk_workbook",
        workspace_id=session.workspace_id,
        title=session.resource_name,
        url=None,
    )


def _require_dingtalk_client(dingtalk_client: DingtalkClient | None) -> DingtalkClient:
    if dingtalk_client is None:
        raise ValueError("DingTalk client is not configured")
    return dingtalk_client


def _load_workbook_sheets(
    *,
    client: DingtalkClient,
    session: DocsEditSessionRecord,
    workbook_id: str,
    app_access_token: str,
) -> tuple[str, dict[str, Any]]:
    preferred_operator_id = str(session.principal_ref.staff_id or "").strip()
    union_id = str(session.principal_ref.union_id or "").strip()

    if preferred_operator_id:
        try:
            sheets = client.list_workbook_sheets(
                workbook_id=workbook_id,
                operator_id=preferred_operator_id,
                app_access_token=app_access_token,
            )
            return preferred_operator_id, sheets
        except ValueError as exc:
            if not _should_retry_with_union_resolution(exc, preferred_operator_id=preferred_operator_id, union_id=union_id):
                raise

    resolved_operator_id = _resolve_operator_id_from_union_id(
        client=client,
        union_id=union_id,
        app_access_token=app_access_token,
    )
    sheets = client.list_workbook_sheets(
        workbook_id=workbook_id,
        operator_id=resolved_operator_id,
        app_access_token=app_access_token,
    )
    return resolved_operator_id, sheets


def _should_retry_with_union_resolution(
    exc: Exception,
    *,
    preferred_operator_id: str,
    union_id: str,
) -> bool:
    if not union_id or not preferred_operator_id or preferred_operator_id == union_id:
        return False
    message = str(exc).lower()
    return "operatorid" in message or "inputargs.invalid" in message or "paramerror-operatorid" in message


def _resolve_operator_id_from_union_id(
    *,
    client: DingtalkClient,
    union_id: str,
    app_access_token: str,
) -> str:
    if not union_id:
        raise ValueError("DingTalk workbook execution requires dingtalk_user_id or union_id")
    try:
        resolved = client.get_userid_by_unionid(
            access_token=app_access_token,
            union_id=union_id,
        )
    except ValueError as exc:
        raise ValueError(
            "DingTalk workbook execution could not resolve operatorId from union_id; "
            "configure a real dingtalk_user_id or grant member lookup permission. "
            f"details: {exc}"
        ) from exc
    if not resolved:
        raise ValueError(
            "DingTalk workbook execution could not resolve operatorId from union_id; "
            "configure a real dingtalk_user_id or grant member lookup permission."
        )
    return resolved


def _require_workbook_authorization(store: GatewayStore, session: DocsEditSessionRecord) -> None:
    credential = store.get_docs_authorization_credential(
        principal_ref=session.principal_ref,
        capability_set=["docs.overwrite"],
    )
    access_token = str(credential.access_token or "").strip() if credential is not None else ""
    if not access_token:
        raise ValueError("docs overwrite credential is missing")


def _column_label(index: int) -> str:
    current = int(index)
    if current <= 0:
        raise ValueError("column index must be positive")
    label = ""
    while current > 0:
        current, remainder = divmod(current - 1, 26)
        label = chr(65 + remainder) + label
    return label
