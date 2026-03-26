#!/usr/bin/env python3
"""DingTalk docs gateway HTTP client for runtime skill use."""

from __future__ import annotations

import argparse
import json
import os
import sys
from typing import Any, Callable
from urllib import parse, request


ResponseOpener = Callable[[request.Request], Any]


class GatewayClient:
    def __init__(
        self,
        *,
        base_url: str | None = None,
        token: str | None = None,
        opener: ResponseOpener | None = None,
    ):
        self.base_url = (base_url or os.environ.get("DINGTALK_GATEWAY_BASE_URL") or "").rstrip("/")
        self.token = token or os.environ.get("DINGTALK_GATEWAY_INTERNAL_TOKEN") or ""
        self.opener = opener or request.urlopen
        if not self.base_url:
            raise ValueError("DINGTALK_GATEWAY_BASE_URL is required")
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
    else:
        raise AssertionError(f"unsupported command: {args.command}")

    sys.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
