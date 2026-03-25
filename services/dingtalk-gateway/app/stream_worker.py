from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass
from typing import Any
from urllib import parse

import httpx
from websockets.sync.client import connect as websocket_connect

from app.config import GatewaySettings
from app.ingest import ingest_generic_event_payload, ingest_message_payload
from app.store import GatewayStore

STREAM_OPEN_CONNECTION_URL = "https://api.dingtalk.com/v1.0/gateway/connections/open"
CHATBOT_MESSAGE_TOPIC = "/v1.0/im/bot/messages/get"

logger = logging.getLogger(__name__)


@dataclass
class StreamHandleResult:
    action: str
    ack: dict[str, Any] | None = None


def default_subscriptions() -> list[dict[str, str]]:
    return [
        {"topic": "*", "type": "EVENT"},
        {"topic": CHATBOT_MESSAGE_TOPIC, "type": "CALLBACK"},
    ]


def build_open_connection_payload(
    settings: GatewaySettings,
    *,
    local_ip: str | None = None,
) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "clientId": settings.app_key,
        "clientSecret": settings.app_secret,
        "subscriptions": default_subscriptions(),
        "ua": f"{settings.service_name}/{settings.version}",
    }
    if local_ip:
        payload["localIp"] = local_ip
    elif settings.stream_local_ip.strip():
        payload["localIp"] = settings.stream_local_ip.strip()
    return payload


def _frame_headers(frame: dict[str, Any]) -> dict[str, Any]:
    headers = frame.get("headers")
    if isinstance(headers, dict):
        return headers
    header = frame.get("header")
    if isinstance(header, dict):
        return header
    return {}


def _parse_json_data(raw_data: Any) -> dict[str, Any]:
    if isinstance(raw_data, dict):
        return raw_data
    if isinstance(raw_data, str) and raw_data.strip():
        return json.loads(raw_data)
    return {}


def _build_ack(frame: dict[str, Any], *, data: dict[str, Any], code: int = 200, message: str = "OK") -> dict[str, Any]:
    headers = _frame_headers(frame)
    return {
        "code": code,
        "headers": {
            "messageId": headers.get("messageId"),
            "contentType": "application/json",
        },
        "message": message,
        "data": json.dumps(data, ensure_ascii=False),
    }


def _callback_payload_from_stream(frame: dict[str, Any]) -> dict[str, Any]:
    payload = _parse_json_data(frame.get("data"))
    if payload.get("conversationId") and not payload.get("chatId"):
        payload["chatId"] = payload["conversationId"]
    if payload.get("chatbotCorpId") and not payload.get("corpId"):
        payload["corpId"] = payload["chatbotCorpId"]
    if payload.get("createA") and not payload.get("createAt"):
        payload["createAt"] = payload["createA"]
    return payload


def _event_payload_from_stream(frame: dict[str, Any]) -> dict[str, Any]:
    payload = _parse_json_data(frame.get("data"))
    headers = _frame_headers(frame)
    if headers.get("eventType"):
        payload.setdefault("eventType", headers["eventType"])
    if headers.get("eventId"):
        payload.setdefault("eventId", headers["eventId"])
    if headers.get("eventCorpId"):
        payload.setdefault("corpId", headers["eventCorpId"])
    if headers.get("eventBornTime"):
        payload.setdefault("eventTime", headers["eventBornTime"])
    return payload


def handle_stream_frame(frame: dict[str, Any], store: GatewayStore) -> StreamHandleResult:
    frame_type = str(frame.get("type") or "").upper()
    headers = _frame_headers(frame)
    topic = str(headers.get("topic") or "")

    if frame_type == "SYSTEM":
        if topic == "ping":
            payload = _parse_json_data(frame.get("data"))
            return StreamHandleResult(action="ack", ack=_build_ack(frame, data={"opaque": payload.get("opaque")}))
        if topic == "disconnect":
            return StreamHandleResult(action="disconnect")
        return StreamHandleResult(action="ack", ack=_build_ack(frame, code=404, message="topic not found", data={"result": "topic not found"}))

    try:
        if frame_type == "CALLBACK":
            if topic != CHATBOT_MESSAGE_TOPIC:
                return StreamHandleResult(action="ack", ack=_build_ack(frame, code=404, message="topic not found", data={"result": "topic not found"}))
            ingest_message_payload(store, _callback_payload_from_stream(frame))
            return StreamHandleResult(action="ack", ack=_build_ack(frame, data={"response": None}))

        if frame_type == "EVENT":
            ingest_generic_event_payload(store, _event_payload_from_stream(frame))
            return StreamHandleResult(action="ack", ack=_build_ack(frame, data={"status": "SUCCESS", "message": "success"}))
    except Exception as exc:
        logger.exception("failed to handle stream frame")
        return StreamHandleResult(
            action="ack",
            ack=_build_ack(frame, code=500, message="internal error", data={"result": str(exc)}),
        )

    return StreamHandleResult(action="ack", ack=_build_ack(frame, code=404, message="topic not found", data={"result": "topic not found"}))


class DingtalkStreamWorker:
    def __init__(
        self,
        settings: GatewaySettings,
        store: GatewayStore,
        *,
        http_client: httpx.Client | None = None,
        local_ip: str | None = None,
    ):
        self.settings = settings
        self.store = store
        self.http_client = http_client or httpx.Client(timeout=20.0)
        self.local_ip = local_ip

    def open_connection(self) -> dict[str, Any]:
        payload = build_open_connection_payload(self.settings, local_ip=self.local_ip)
        response = self.http_client.post(
            STREAM_OPEN_CONNECTION_URL,
            json=payload,
            headers={"Accept": "application/json"},
        )
        response.raise_for_status()
        data = response.json()
        endpoint = data.get("endpoint")
        ticket = data.get("ticket")
        if not endpoint or not ticket:
            raise ValueError("DingTalk stream open connection response missing endpoint or ticket")
        return {"endpoint": str(endpoint), "ticket": str(ticket)}

    @staticmethod
    def websocket_url(endpoint: str, ticket: str) -> str:
        parsed = parse.urlparse(endpoint)
        query = parse.parse_qsl(parsed.query, keep_blank_values=True)
        query = [(key, value) for key, value in query if key != "ticket"]
        query.append(("ticket", ticket))
        return parse.urlunparse(parsed._replace(query=parse.urlencode(query)))

    def run_once(self) -> None:
        connection = self.open_connection()
        websocket_url = self.websocket_url(connection["endpoint"], connection["ticket"])
        with websocket_connect(websocket_url, ping_interval=None, open_timeout=20, close_timeout=5) as websocket:
            for raw_message in websocket:
                frame = json.loads(raw_message)
                result = handle_stream_frame(frame, self.store)
                if result.ack is not None:
                    websocket.send(json.dumps(result.ack, ensure_ascii=False))
                if result.action == "disconnect":
                    break

    def start_forever(self) -> None:
        while True:
            try:
                self.run_once()
            except KeyboardInterrupt:  # pragma: no cover - manual shutdown path
                raise
            except Exception:
                logger.exception("dingtalk stream worker disconnected unexpectedly")
                time.sleep(self.settings.stream_reconnect_delay_seconds)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = GatewaySettings()
    if not settings.app_key.strip() or not settings.app_secret.strip():
        raise SystemExit("DingTalk stream worker requires DINGTALK_GATEWAY_APP_KEY and DINGTALK_GATEWAY_APP_SECRET")
    store = GatewayStore(settings.database_path)
    worker = DingtalkStreamWorker(settings, store)
    worker.start_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
