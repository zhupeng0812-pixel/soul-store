#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import httpx

from app.utils.token_governance_validation import (
    load_json_input,
    normalize_snapshot_batch,
    normalize_usage_batch,
)


def main() -> int:
    parser = argparse.ArgumentParser(description="Token governance validation helper")
    subparsers = parser.add_subparsers(dest="command", required=True)

    extract_parser = subparsers.add_parser(
        "extract-usage",
        help="extract normalized usage events from OTel JSON export",
    )
    extract_parser.add_argument("--otel-file", required=True, help="OTel json/jsonl export path")
    extract_parser.add_argument("--output", help="write normalized usage batch to file")
    extract_parser.add_argument("--default-instance-id", help="fallback instance_id")

    usage_parser = subparsers.add_parser(
        "ingest-usage",
        help="post normalized usage events to SoulStore ingest endpoint",
    )
    usage_parser.add_argument("--file", required=True, help="normalized usage json file")
    usage_parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="SoulStore base url")
    usage_parser.add_argument("--ingest-token", required=True, help="X-Ingest-Token value")

    snapshot_parser = subparsers.add_parser(
        "ingest-snapshots",
        help="post session snapshot batch to SoulStore ingest endpoint",
    )
    snapshot_parser.add_argument("--file", required=True, help="snapshot json file")
    snapshot_parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="SoulStore base url")
    snapshot_parser.add_argument("--ingest-token", required=True, help="X-Ingest-Token value")

    reconcile_parser = subparsers.add_parser(
        "reconcile",
        help="query reconciliation result from SoulStore",
    )
    reconcile_parser.add_argument("--base-url", default="http://127.0.0.1:8000", help="SoulStore base url")
    reconcile_parser.add_argument("--instance-id", help="filter instance id")
    reconcile_parser.add_argument("--limit", type=int, default=20)
    reconcile_parser.add_argument("--only-mismatched", action="store_true")
    reconcile_parser.add_argument("--bearer-token", help="existing access token")
    reconcile_parser.add_argument("--username", help="login username if bearer token not provided")
    reconcile_parser.add_argument("--password", help="login password if bearer token not provided")

    args = parser.parse_args()
    if args.command == "extract-usage":
        payload = load_json_input(args.otel_file)
        batch = normalize_usage_batch(payload, default_instance_id=args.default_instance_id)
        _write_or_print(batch, args.output)
        return 0
    if args.command == "ingest-usage":
        payload = normalize_usage_batch(load_json_input(args.file))
        return _post_json(
            f"{args.base_url.rstrip('/')}/api/v1/token-usage/ingest/openclaw/usage",
            payload,
            headers={"X-Ingest-Token": args.ingest_token},
        )
    if args.command == "ingest-snapshots":
        payload = normalize_snapshot_batch(load_json_input(args.file))
        return _post_json(
            f"{args.base_url.rstrip('/')}/api/v1/token-usage/ingest/openclaw/session-snapshots",
            payload,
            headers={"X-Ingest-Token": args.ingest_token},
        )
    if args.command == "reconcile":
        token = args.bearer_token or _login(args.base_url, args.username, args.password)
        return _post_json(
            f"{args.base_url.rstrip('/')}/api/v1/token-usage/reconcile",
            None,
            headers={"Authorization": f"Bearer {token}"},
            params={
                "instance_id": args.instance_id,
                "limit": args.limit,
                "only_mismatched": args.only_mismatched,
            },
        )
    return 1


def _write_or_print(payload: dict, output: str | None) -> None:
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if output:
        Path(output).write_text(text + "\n", encoding="utf-8")
        print(f"wrote {output}")
        return
    print(text)


def _login(base_url: str, username: str | None, password: str | None) -> str:
    if not username or not password:
        raise SystemExit("reconcile requires --bearer-token or --username/--password")
    with httpx.Client(base_url=base_url.rstrip("/"), timeout=30.0) as client:
        resp = client.post(
            "/api/v1/auth/login",
            json={"username": username, "password": password},
        )
        _ensure_ok(resp)
        return resp.json()["access_token"]


def _post_json(
    url: str,
    payload: dict | None,
    *,
    headers: dict[str, str],
    params: dict[str, object] | None = None,
) -> int:
    filtered_params = {k: v for k, v in (params or {}).items() if v not in (None, "")}
    with httpx.Client(timeout=30.0) as client:
        resp = client.post(url, json=payload, headers=headers, params=filtered_params)
        _ensure_ok(resp)
        print(json.dumps(resp.json(), ensure_ascii=False, indent=2))
    return 0


def _ensure_ok(resp: httpx.Response) -> None:
    if resp.status_code >= 400:
        print(resp.text, file=sys.stderr)
        resp.raise_for_status()


if __name__ == "__main__":
    raise SystemExit(main())
