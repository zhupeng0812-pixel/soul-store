import json
import uuid
from types import SimpleNamespace

import pytest
from starlette.requests import Request
from starlette.responses import Response

from app.api import openclaw_files


def _stat_payload(path: str, *, size: int, mtime: float, is_dir: bool = False) -> bytes:
    return json.dumps(
        {
            "path": path,
            "size": size,
            "mtime": mtime,
            "is_dir": is_dir,
        }
    ).encode("utf-8")


def _fake_user():
    return SimpleNamespace(type="superadmin", org_id=None, id=None)


def _fake_instance():
    return SimpleNamespace(id=uuid.uuid4(), ecs_id=uuid.uuid4())


def _build_request(*, body: bytes, content_type: str) -> Request:
    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    scope = {
        "type": "http",
        "method": "PUT",
        "path": "/",
        "headers": [(b"content-type", content_type.encode("utf-8"))],
    }
    return Request(scope, receive)


@pytest.mark.asyncio
async def test_get_instance_file_include_meta_returns_version_token_for_text_file(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    instance = _fake_instance()
    relative_path = "workspace/demo.txt"
    body = b"hello world\n"
    mtime = 1742659200.123456

    async def fake_get_instance_and_port(db, instance_id_arg, scoped_org_id, scoped_owner_id):
        assert instance_id_arg == instance_id
        return instance, 8787, f"openclaw-{instance.id.hex[:8]}"

    async def fake_proxy_file_request(
        db,
        ecs_id,
        container_name,
        container_port,
        method,
        path,
        body=None,
        content_length=None,
        extra_headers=None,
        display_name=None,
        **kwargs,
    ):
        if method == "GET" and path == f"/files/{relative_path}":
            return 200, "text/plain; charset=utf-8", b"hello world\n"
        if method == "GET" and path == f"/files/{relative_path}?stat=true":
            return 200, "application/json", _stat_payload(relative_path, size=len(body or b"hello world\n"), mtime=mtime)
        raise AssertionError(f"unexpected request: {method} {path}")

    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)
    monkeypatch.setattr(openclaw_files.ssh_service, "proxy_file_request", fake_proxy_file_request)

    response = await openclaw_files.get_instance_files(
        instance_id=instance_id,
        path=relative_path,
        include_meta=True,
        db=None,
        current_user=_fake_user(),
    )

    assert isinstance(response, openclaw_files.JSONResponse)
    payload = json.loads(response.body.decode("utf-8"))
    assert payload["kind"] == "text"
    assert payload["path"] == relative_path
    assert payload["content"] == "hello world\n"
    assert payload["size"] == len(body)
    assert payload["content_type"] == "text/plain"
    assert payload["updated_at"]
    assert payload["version_token"] == openclaw_files._build_remote_text_file_version_token(
        body=body,
        stat_payload={"size": len(body), "mtime": mtime},
    )


@pytest.mark.asyncio
async def test_put_instance_file_returns_conflict_for_stale_base_version_token(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    instance = _fake_instance()
    relative_path = "workspace/demo.txt"
    current_body = b"remote current\n"
    current_mtime = 1742659200.223344
    writes: list[bytes] = []

    async def fake_get_instance_and_port(db, instance_id_arg, scoped_org_id, scoped_owner_id):
        assert instance_id_arg == instance_id
        return instance, 8787, f"openclaw-{instance.id.hex[:8]}"

    async def fake_proxy_file_request(
        db,
        ecs_id,
        container_name,
        container_port,
        method,
        path,
        body=None,
        content_length=None,
        extra_headers=None,
        display_name=None,
        **kwargs,
    ):
        if method == "GET" and path == f"/files/{relative_path}":
            return 200, "text/plain; charset=utf-8", current_body
        if method == "GET" and path == f"/files/{relative_path}?stat=true":
            return 200, "application/json", _stat_payload(relative_path, size=len(current_body), mtime=current_mtime)
        if method == "PUT":
            writes.append(body or b"")
            return 200, "application/json", b'{"status":"ok"}'
        raise AssertionError(f"unexpected request: {method} {path}")

    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)
    monkeypatch.setattr(openclaw_files.ssh_service, "proxy_file_request", fake_proxy_file_request)

    request = _build_request(
        body=json.dumps(
            {
                "content": "local next\n",
                "base_version_token": "mtime=1.000000;size=1;sha256=stale",
                "force": False,
            }
        ).encode("utf-8"),
        content_type="application/json",
    )

    response = await openclaw_files.put_instance_file(
        instance_id=instance_id,
        path=relative_path,
        request=request,
        db=None,
        current_user=_fake_user(),
    )

    assert isinstance(response, openclaw_files.JSONResponse)
    payload = json.loads(response.body.decode("utf-8"))
    assert response.status_code == 409
    assert payload["error_code"] == "remote_file_conflict"
    assert payload["can_force"] is True
    assert payload["current_version_token"] == openclaw_files._build_remote_text_file_version_token(
        body=current_body,
        stat_payload={"size": len(current_body), "mtime": current_mtime},
    )
    assert writes == []


@pytest.mark.asyncio
async def test_put_instance_file_force_overwrite_returns_new_version_token(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    instance = _fake_instance()
    relative_path = "workspace/demo.txt"
    current_state = {
        "body": b"remote current\n",
        "mtime": 1742659200.300000,
    }

    async def fake_get_instance_and_port(db, instance_id_arg, scoped_org_id, scoped_owner_id):
        assert instance_id_arg == instance_id
        return instance, 8787, f"openclaw-{instance.id.hex[:8]}"

    async def fake_proxy_file_request(
        db,
        ecs_id,
        container_name,
        container_port,
        method,
        path,
        body=None,
        content_length=None,
        extra_headers=None,
        display_name=None,
        **kwargs,
    ):
        if method == "GET" and path == f"/files/{relative_path}":
            return 200, "text/plain; charset=utf-8", current_state["body"]
        if method == "GET" and path == f"/files/{relative_path}?stat=true":
            return 200, "application/json", _stat_payload(
                relative_path,
                size=len(current_state["body"]),
                mtime=current_state["mtime"],
            )
        if method == "PUT" and path == f"/files/{relative_path}":
            current_state["body"] = body or b""
            current_state["mtime"] = 1742659300.500000
            return 200, "application/json", b'{"status":"ok"}'
        raise AssertionError(f"unexpected request: {method} {path}")

    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)
    monkeypatch.setattr(openclaw_files.ssh_service, "proxy_file_request", fake_proxy_file_request)

    request = _build_request(
        body=json.dumps(
            {
                "content": "forced next\n",
                "base_version_token": "mtime=1.000000;size=1;sha256=stale",
                "force": True,
            }
        ).encode("utf-8"),
        content_type="application/json",
    )

    response = await openclaw_files.put_instance_file(
        instance_id=instance_id,
        path=relative_path,
        request=request,
        db=None,
        current_user=_fake_user(),
    )

    assert isinstance(response, openclaw_files.JSONResponse)
    payload = json.loads(response.body.decode("utf-8"))
    assert response.status_code == 200
    assert payload["ok"] is True
    assert payload["path"] == relative_path
    assert payload["size"] == len(b"forced next\n")
    assert payload["version_token"] == openclaw_files._build_remote_text_file_version_token(
        body=b"forced next\n",
        stat_payload={"size": len(b"forced next\n"), "mtime": 1742659300.5},
    )


@pytest.mark.asyncio
async def test_put_instance_file_legacy_plain_text_write_still_proxies_directly(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    instance = _fake_instance()
    relative_path = "workspace/legacy.txt"
    calls: list[tuple[str, str, bytes | None]] = []

    async def fake_get_instance_and_port(db, instance_id_arg, scoped_org_id, scoped_owner_id):
        assert instance_id_arg == instance_id
        return instance, 8787, f"openclaw-{instance.id.hex[:8]}"

    async def fake_proxy_file_request(
        db,
        ecs_id,
        container_name,
        container_port,
        method,
        path,
        body=None,
        content_length=None,
        extra_headers=None,
        display_name=None,
        **kwargs,
    ):
        calls.append((method, path, body))
        if method == "PUT" and path == f"/files/{relative_path}":
            return 200, "application/json", b'{"status":"ok"}'
        raise AssertionError(f"unexpected request: {method} {path}")

    monkeypatch.setattr(openclaw_files, "_get_instance_and_port", fake_get_instance_and_port)
    monkeypatch.setattr(openclaw_files.ssh_service, "proxy_file_request", fake_proxy_file_request)

    request = _build_request(body=b"legacy body\n", content_type="text/plain")

    response = await openclaw_files.put_instance_file(
        instance_id=instance_id,
        path=relative_path,
        request=request,
        db=None,
        current_user=_fake_user(),
    )

    assert isinstance(response, Response)
    assert response.status_code == 200
    assert calls == [("PUT", f"/files/{relative_path}", b"legacy body\n")]
