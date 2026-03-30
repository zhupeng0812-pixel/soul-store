#!/usr/bin/env python3
"""Operational DingTalk gateway HTTP client for runtime skill use."""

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

    def list_events(
        self,
        *,
        status: str | None = None,
        event_type: str | None = None,
        source: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        query = {"limit": limit}
        if status:
            query["status_filter"] = status
        if event_type:
            query["event_type"] = event_type
        if source:
            query["source"] = source
        return self._request("GET", f"/api/v1/internal/events?{parse.urlencode(query)}")

    def get_event(self, event_id: str) -> dict[str, Any]:
        return self._request("GET", f"/api/v1/internal/events/{event_id}")

    def verify_config(self) -> dict[str, Any]:
        return self._request("GET", "/api/v1/internal/dingtalk/verify-config")

    def ack_event(self, event_id: str) -> dict[str, Any]:
        return self._request("POST", f"/api/v1/internal/events/{event_id}/ack")

    def replay_event(self, event_id: str) -> dict[str, Any]:
        return self._request("POST", f"/api/v1/internal/events/{event_id}/replay")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="DingTalk ops gateway helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    list_events = subparsers.add_parser("list-events")
    list_events.add_argument("--status")
    list_events.add_argument("--event-type")
    list_events.add_argument("--source")
    list_events.add_argument("--limit", type=int, default=20)

    get_event = subparsers.add_parser("get-event")
    get_event.add_argument("--event-id", required=True)

    subparsers.add_parser("verify-config")

    ack_event = subparsers.add_parser("ack-event")
    ack_event.add_argument("--event-id", required=True)

    replay_event = subparsers.add_parser("replay-event")
    replay_event.add_argument("--event-id", required=True)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    client = GatewayClient()
    if args.command == "list-events":
        payload = client.list_events(
            status=args.status,
            event_type=args.event_type,
            source=args.source,
            limit=args.limit,
        )
    elif args.command == "get-event":
        payload = client.get_event(args.event_id)
    elif args.command == "verify-config":
        payload = client.verify_config()
    elif args.command == "ack-event":
        payload = client.ack_event(args.event_id)
    elif args.command == "replay-event":
        payload = client.replay_event(args.event_id)
    else:
        raise AssertionError(f"unsupported command: {args.command}")

    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
