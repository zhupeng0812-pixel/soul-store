from __future__ import annotations

import json
from typing import Any, Callable
from urllib import error, parse, request

from app.config import GatewaySettings

DINGTALK_APP_TOKEN_URL = "https://api.dingtalk.com/v1.0/oauth2/accessToken"
DINGTALK_OAPI_GETTOKEN_URL = "https://oapi.dingtalk.com/gettoken"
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
