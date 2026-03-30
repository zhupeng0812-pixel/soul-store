from __future__ import annotations

import json
from typing import Any, Callable
from urllib import error, parse, request

from app.config import GatewaySettings

DINGTALK_APP_TOKEN_URL = "https://api.dingtalk.com/v1.0/oauth2/accessToken"
DINGTALK_KNOWLEDGE_DOCS_URL = "https://api.dingtalk.com/v1.0/doc/workspaces/{workspace_id}/docs"
DINGTALK_WIKI_NODE_URL = "https://api.dingtalk.com/v2.0/wiki/nodes/{node_id}"
DINGTALK_WORKBOOK_SHEETS_URL = "https://api.dingtalk.com/v1.0/doc/workbooks/{workbook_id}/sheets"
DINGTALK_WORKBOOK_SHEET_URL = "https://api.dingtalk.com/v1.0/doc/workbooks/{workbook_id}/sheets/{sheet_id}"
DINGTALK_WORKBOOK_RANGE_URL = (
    "https://api.dingtalk.com/v1.0/doc/workbooks/{workbook_id}/sheets/{sheet_id}/ranges/{range_address}"
)
DINGTALK_WORKBOOK_INSERT_ROWS_URL = (
    "https://api.dingtalk.com/v1.0/doc/workbooks/{workbook_id}/sheets/{sheet_id}/insertRowsBefore"
)
DINGTALK_OAPI_GETTOKEN_URL = "https://oapi.dingtalk.com/gettoken"
DINGTALK_OAPI_GET_USERID_BY_UNIONID_URL = "https://oapi.dingtalk.com/topapi/user/getbyunionid"
DINGTALK_OAPI_ASYNC_SEND_MESSAGE_URL = "https://oapi.dingtalk.com/topapi/message/corpconversation/asyncsend_v2"

ResponseOpener = Callable[[request.Request], Any]


class DingtalkClient:
    def __init__(self, settings: GatewaySettings, *, opener: ResponseOpener | None = None):
        self.settings = settings
        self.opener = opener or request.urlopen

    def _post_json(
        self,
        url: str,
        payload: dict[str, Any],
        *,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        return self._send_json("POST", url, payload, headers=headers)

    def _send_json(
        self,
        method: str,
        url: str,
        payload: dict[str, Any],
        *,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        req = request.Request(
            url=url,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json", **(headers or {})},
            method=method,
        )
        raw = self._read_response(req)
        return json.loads(raw) if raw else {}

    def _get_json(self, url: str) -> dict[str, Any]:
        req = request.Request(url=url, method="GET")
        raw = self._read_response(req)
        return json.loads(raw) if raw else {}

    def _get_json_with_headers(
        self,
        url: str,
        *,
        headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        req = request.Request(url=url, headers=headers or {}, method="GET")
        raw = self._read_response(req)
        return json.loads(raw) if raw else {}

    def _read_response(self, req: request.Request) -> str:
        try:
            with self.opener(req) as response:
                return response.read().decode("utf-8")
        except error.HTTPError as exc:
            raise self._build_http_error(req, exc) from exc

    def _build_http_error(self, req: request.Request, exc: error.HTTPError) -> ValueError:
        raw_body = ""
        if exc.fp is not None:
            try:
                raw_body = exc.read().decode("utf-8")
            except Exception:
                raw_body = ""
        code = None
        message = None
        if raw_body:
            try:
                payload = json.loads(raw_body)
            except json.JSONDecodeError:
                payload = None
            if isinstance(payload, dict):
                code = payload.get("code") or payload.get("errcode")
                message = payload.get("message") or payload.get("errmsg")
        details = [f"http_status={exc.code}", f"method={req.get_method()}", f"url={req.full_url}"]
        if code:
            details.append(f"code={code}")
        if message:
            details.append(f"message={message}")
        elif raw_body:
            details.append(f"body={raw_body}")
        return ValueError(f"DingTalk API request failed: {', '.join(details)}")

    def get_app_access_token(self) -> str:
        response = self._post_json(
            DINGTALK_APP_TOKEN_URL,
            {
                "appKey": self.settings.app_key,
                "appSecret": self.settings.app_secret,
            },
        )
        token = response.get("accessToken") or response.get("access_token")
        if not token:
            raise ValueError("DingTalk app access token response missing token")
        return str(token)

    def build_user_authorization_url(
        self,
        *,
        redirect_uri: str,
        state: str,
        scope_codes: list[str],
    ) -> str:
        if not redirect_uri.strip():
            raise ValueError("DingTalk docs authorization redirect URI is required")
        query = parse.urlencode(
            {
                "client_id": self.settings.app_key,
                "redirect_uri": redirect_uri,
                "state": state,
                "response_type": "code",
                "prompt": "consent",
                "scope": " ".join(scope_codes),
            },
            quote_via=parse.quote,
        )
        return f"https://login.dingtalk.com/oauth2/auth?{query}"

    def exchange_user_access_token(self, auth_code: str) -> dict[str, Any]:
        response = self._post_json(
            DINGTALK_APP_TOKEN_URL.replace("/accessToken", "/userAccessToken"),
            {
                "clientId": self.settings.app_key,
                "clientSecret": self.settings.app_secret,
                "code": auth_code,
                "refreshToken": "",
                "grantType": "authorization_code",
            },
        )
        token = response.get("accessToken") or response.get("access_token")
        if not token:
            raise ValueError("DingTalk user access token response missing token")
        return response

    def get_oapi_access_token(self) -> str:
        query = parse.urlencode(
            {
                "appkey": self.settings.app_key,
                "appsecret": self.settings.app_secret,
            }
        )
        response = self._get_json(f"{DINGTALK_OAPI_GETTOKEN_URL}?{query}")
        token = response.get("access_token")
        if not token:
            raise ValueError("DingTalk legacy access token response missing token")
        return str(token)

    def reply_via_session_webhook(
        self,
        *,
        session_webhook: str,
        text: str,
        staff_id: str | None = None,
    ) -> dict[str, Any]:
        access_token = self.get_app_access_token()
        payload: dict[str, Any] = {
            "msgtype": "text",
            "text": {"content": text},
        }
        if staff_id:
            payload["at"] = {"atUserIds": [staff_id], "isAtAll": False}
        response = self._post_json(
            session_webhook,
            payload,
            headers={"x-acs-dingtalk-access-token": access_token},
        )
        errcode = response.get("errcode")
        if errcode not in (None, 0):
            errmsg = response.get("errmsg") or "unknown error"
            raise ValueError(f"DingTalk session webhook reply failed: errcode={errcode}, errmsg={errmsg}")
        return response

    def send_work_notice(self, *, user_ids: list[str], text: str) -> dict[str, Any]:
        if not self.settings.agent_id:
            raise ValueError("DingTalk agent id is required for work notice delivery")
        access_token = self.get_oapi_access_token()
        payload = {
            "agent_id": int(str(self.settings.agent_id)),
            "userid_list": ",".join(user_ids),
            "to_all_user": False,
            "msg": {
                "msgtype": "text",
                "text": {"content": text},
            },
        }
        response = self._post_json(
            f"{DINGTALK_OAPI_ASYNC_SEND_MESSAGE_URL}?access_token={parse.quote(access_token)}",
            payload,
        )
        errcode = response.get("errcode")
        if errcode not in (None, 0):
            errmsg = response.get("errmsg") or "unknown error"
            raise ValueError(f"DingTalk work notice failed: errcode={errcode}, errmsg={errmsg}")
        return response

    def get_userid_by_unionid(self, *, access_token: str, union_id: str) -> str | None:
        response = self._post_json(
            f"{DINGTALK_OAPI_GET_USERID_BY_UNIONID_URL}?access_token={parse.quote(access_token)}",
            {"unionid": union_id},
        )
        errcode = response.get("errcode")
        if errcode not in (None, 0):
            errmsg = response.get("errmsg") or response.get("message") or "unknown error"
            raise ValueError(f"DingTalk getbyunionid failed: errcode={errcode}, errmsg={errmsg}")
        result = response.get("result") or response
        if isinstance(result, dict):
            user_id = result.get("userid") or result.get("userId")
            if user_id:
                return str(user_id)
        return None

    def get_wiki_node(
        self,
        *,
        node_id: str,
        operator_id: str,
        user_access_token: str,
    ) -> dict[str, Any]:
        query = parse.urlencode({"operatorId": operator_id})
        return self._get_json_with_headers(
            f"{DINGTALK_WIKI_NODE_URL.format(node_id=parse.quote(str(node_id), safe=''))}?{query}",
            headers={"x-acs-dingtalk-access-token": user_access_token},
        )

    def create_knowledge_doc(
        self,
        *,
        workspace_id: str,
        operator_id: str,
        name: str,
        doc_type: str,
        parent_node_id: str | None,
        user_access_token: str,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "name": name,
            "docType": doc_type,
            "operatorId": operator_id,
        }
        if parent_node_id:
            payload["parentNodeId"] = parent_node_id
        return self._post_json(
            DINGTALK_KNOWLEDGE_DOCS_URL.format(workspace_id=parse.quote(str(workspace_id), safe="")),
            payload,
            headers={"x-acs-dingtalk-access-token": user_access_token},
        )

    def list_workbook_sheets(
        self,
        *,
        workbook_id: str,
        operator_id: str,
        app_access_token: str,
    ) -> dict[str, Any]:
        query = parse.urlencode({"operatorId": operator_id})
        return self._get_json_with_headers(
            f"{DINGTALK_WORKBOOK_SHEETS_URL.format(workbook_id=parse.quote(str(workbook_id), safe=''))}?{query}",
            headers={"x-acs-dingtalk-access-token": app_access_token},
        )

    def get_workbook_sheet(
        self,
        *,
        workbook_id: str,
        sheet_id: str,
        operator_id: str,
        app_access_token: str,
    ) -> dict[str, Any]:
        query = parse.urlencode({"operatorId": operator_id})
        return self._get_json_with_headers(
            DINGTALK_WORKBOOK_SHEET_URL.format(
                workbook_id=parse.quote(str(workbook_id), safe=""),
                sheet_id=parse.quote(str(sheet_id), safe=""),
            )
            + f"?{query}",
            headers={"x-acs-dingtalk-access-token": app_access_token},
        )

    def get_workbook_range(
        self,
        *,
        workbook_id: str,
        sheet_id: str,
        range_address: str,
        operator_id: str,
        app_access_token: str,
        select: list[str] | None = None,
    ) -> dict[str, Any]:
        query_payload: dict[str, str] = {}
        if select:
            query_payload["select"] = ",".join(str(item).strip() for item in select if str(item).strip())
        query_payload["operatorId"] = operator_id
        query = parse.urlencode(query_payload)
        return self._get_json_with_headers(
            DINGTALK_WORKBOOK_RANGE_URL.format(
                workbook_id=parse.quote(str(workbook_id), safe=""),
                sheet_id=parse.quote(str(sheet_id), safe=""),
                range_address=parse.quote(str(range_address), safe=""),
            )
            + f"?{query}",
            headers={"x-acs-dingtalk-access-token": app_access_token},
        )

    def update_workbook_range(
        self,
        *,
        workbook_id: str,
        sheet_id: str,
        range_address: str,
        operator_id: str,
        app_access_token: str,
        values: list[list[Any | None]],
    ) -> dict[str, Any]:
        query = parse.urlencode({"operatorId": operator_id})
        return self._send_json(
            "PUT",
            DINGTALK_WORKBOOK_RANGE_URL.format(
                workbook_id=parse.quote(str(workbook_id), safe=""),
                sheet_id=parse.quote(str(sheet_id), safe=""),
                range_address=parse.quote(str(range_address), safe=""),
            )
            + f"?{query}",
            {"values": values},
            headers={"x-acs-dingtalk-access-token": app_access_token},
        )

    def insert_workbook_rows(
        self,
        *,
        workbook_id: str,
        sheet_id: str,
        operator_id: str,
        app_access_token: str,
        row: int,
        row_count: int,
    ) -> dict[str, Any]:
        query = parse.urlencode({"operatorId": operator_id})
        return self._post_json(
            DINGTALK_WORKBOOK_INSERT_ROWS_URL.format(
                workbook_id=parse.quote(str(workbook_id), safe=""),
                sheet_id=parse.quote(str(sheet_id), safe=""),
            )
            + f"?{query}",
            {"row": int(row), "rowCount": int(row_count)},
            headers={"x-acs-dingtalk-access-token": app_access_token},
        )
