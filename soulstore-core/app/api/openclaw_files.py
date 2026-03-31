"""File relay API: proxy HTTP requests to soul-agent sidecar containers via SSH direct-tcpip."""
import asyncio
import hashlib
import json
import posixpath
import shlex
import tempfile
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote, urlencode

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse
from jose import JWTError, jwt
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.auth.access import org_scope, owner_scope
from app.auth.deps import get_current_user
from app.config import settings
from app.db.database import get_db
from app.models.skill import InstanceSkill, Skill
from app.models.user import User
from app.schemas.openclaw_runtime import (
    OpenClawAppSkillListResponse,
    OpenClawRuntimePlatformInstallRef,
    OpenClawRuntimePlatformReleaseRef,
    OpenClawRuntimePlatformSkillRef,
    OpenClawRuntimeSkillInstallFromUrlRequest,
    OpenClawRuntimeSkillEntry,
    OpenClawRuntimeSkillListResponse,
    OpenClawRuntimeSkillMismatch,
    OpenClawRuntimeSkillUpdateRequest,
)
from app.schemas.openclaw_file import (
    OpenClawRemoteFileConflictResponse,
    OpenClawRemoteTextFileResponse,
    OpenClawRemoteTextFileWriteRequest,
    OpenClawRemoteTextFileWriteResponse,
)
from app.services.bridge_connection_pool import bridge_pool
from app.services import deploy_service as deploy_svc
from app.services import openclaw_config_service as config_svc
from app.services import openclaw_service as oc_svc
from app.services import ssh_service
from app.services import skill_bundle_service
from app.services.deploy_service import (
    RUNTIME_ENV_NAME,
    SSH_PATH_PREFIX,
    _parse_env_file,
    _resolve_base_dir,
    _short_id,
    _sidecar_host_port,
    sync_effective_openclaw_config_to_remote,
)

router = APIRouter(prefix="/openclaw", tags=["openclaw-files"])

APP_SKILLS_ROOT = "/app/skills"
DEFAULT_OPENCLAW_HOME_CANDIDATES = (
    "/home/node/.openclaw",
)
OPENCLAW_CONFIG_MISSING_SENTINEL = "__SOULSTORE_OPENCLAW_CONFIG_MISSING__"
ONLYOFFICE_CALLBACK_SAVE_STATUSES = {2, 6}
ONLYOFFICE_CALLBACK_FAILED_STATUSES = {3, 7}
ONLYOFFICE_FORCE_SAVE_TIMEOUT_SECONDS = 20.0
ONLYOFFICE_FORCE_SAVE_POLL_INTERVAL_SECONDS = 0.5
OFFICE_ACCESS_TOKEN_TYPE = "openclaw_office_access"
OFFICE_ACCESS_TOKEN_TTL_SECONDS = 30 * 60
ONLYOFFICE_DOCUMENT_TYPE_BY_EXTENSION = {
    ".doc": "word",
    ".docx": "word",
    ".wps": "word",
    ".wpt": "word",
    ".xls": "cell",
    ".xlsx": "cell",
    ".xlsm": "cell",
    ".xlsb": "cell",
    ".ods": "cell",
    ".csv": "cell",
    ".et": "cell",
    ".ett": "cell",
    ".ppt": "slide",
    ".pptx": "slide",
    ".dps": "slide",
    ".dpt": "slide",
}
ONLYOFFICE_FORCE_SAVE_WAITERS: dict[str, asyncio.Future[dict[str, Any]]] = {}
ADDITIONAL_TEXTUAL_CONTENT_TYPES = {
    "application/json",
    "application/javascript",
    "application/x-javascript",
    "application/xml",
    "application/x-sh",
    "application/x-shellscript",
    "application/yaml",
    "application/x-yaml",
}


class RenameRequest(BaseModel):
    new_path: str


class OfficeForceSaveRequest(BaseModel):
    document_key: str | None = None


def _normalize_content_type(value: str | None) -> str:
    return str(value or "").split(";", 1)[0].strip().lower()


def _is_textual_content_type(value: str | None) -> bool:
    normalized = _normalize_content_type(value)
    return normalized.startswith("text/") or normalized in ADDITIONAL_TEXTUAL_CONTENT_TYPES


def _normalize_optional_version_token(value: str | None) -> str | None:
    normalized = str(value or "").strip()
    return normalized or None


def _coerce_remote_file_updated_at(mtime: Any) -> datetime | None:
    if isinstance(mtime, bool) or not isinstance(mtime, (int, float)):
        return None
    return datetime.fromtimestamp(float(mtime), tz=timezone.utc)


def _build_remote_text_file_version_token(
    *,
    body: bytes,
    stat_payload: dict[str, Any] | None,
) -> str:
    size = None
    mtime = None
    if isinstance(stat_payload, dict):
        raw_size = stat_payload.get("size")
        raw_mtime = stat_payload.get("mtime")
        if isinstance(raw_size, (int, float)) and not isinstance(raw_size, bool):
            size = int(raw_size)
        if isinstance(raw_mtime, (int, float)) and not isinstance(raw_mtime, bool):
            mtime = float(raw_mtime)
    if size is None:
        size = len(body)
    digest = hashlib.sha256(body).hexdigest()
    mtime_str = f"{mtime:.6f}" if mtime is not None else "unknown"
    return f"mtime={mtime_str};size={int(size)};sha256={digest}"


async def _read_remote_instance_file_stat(
    db: AsyncSession,
    *,
    instance,
    host_port: int,
    container_name: str,
    relative_path: str,
    missing_ok: bool = False,
) -> dict[str, Any] | None:
    status_code, _content_type, body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="GET",
        path=f"/files/{relative_path}?stat=true",
        display_name=container_name,
    )
    if missing_ok and status_code == status.HTTP_404_NOT_FOUND:
        return None
    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=body.decode(errors="replace"))
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Remote file stat payload is invalid",
        ) from exc
    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Remote file stat payload is invalid",
        )
    return payload


async def _read_remote_instance_text_snapshot(
    db: AsyncSession,
    *,
    instance,
    host_port: int,
    container_name: str,
    relative_path: str,
    missing_ok: bool = False,
) -> dict[str, Any] | None:
    status_code, content_type, body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="GET",
        path=f"/files/{relative_path}",
        display_name=container_name,
    )
    if missing_ok and status_code == status.HTTP_404_NOT_FOUND:
        return None
    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=body.decode(errors="replace"))
    stat_payload = await _read_remote_instance_file_stat(
        db,
        instance=instance,
        host_port=host_port,
        container_name=container_name,
        relative_path=relative_path,
        missing_ok=missing_ok,
    )
    if not stat_payload:
        return None
    if bool(stat_payload.get("is_dir")):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Remote path points to a directory, not a text file",
        )
    if not _is_textual_content_type(content_type):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Structured remote file editing only supports text files",
        )
    try:
        content = body.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Structured remote file editing only supports UTF-8 text files",
        ) from exc
    updated_at = _coerce_remote_file_updated_at(stat_payload.get("mtime"))
    version_token = _build_remote_text_file_version_token(body=body, stat_payload=stat_payload)
    return {
        "path": relative_path,
        "content": content,
        "body": body,
        "size": int(stat_payload.get("size") or len(body)),
        "updated_at": updated_at,
        "content_type": _normalize_content_type(content_type) or "text/plain",
        "version_token": version_token,
        "stat_payload": stat_payload,
    }


def _normalize_office_relative_path(value: str) -> str:
    normalized = posixpath.normpath(f"/{str(value or '').replace('\\', '/')}").lstrip("/")
    if not normalized or normalized == "." or normalized.startswith("../"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Invalid office document path",
        )
    return normalized


def _resolve_onlyoffice_document_type(value: str | None) -> str | None:
    extension = posixpath.splitext(str(value or ""))[1].lower()
    return ONLYOFFICE_DOCUMENT_TYPE_BY_EXTENSION.get(extension)


def _normalize_external_base_url(value: str | None) -> str:
    return str(value or "").strip().rstrip("/")


def _resolve_public_base_url(request: Request) -> str:
    configured = _normalize_external_base_url(settings.server_public_base_url)
    if configured:
        return configured
    return str(request.base_url).rstrip("/")


def _build_office_access_token(
    *,
    instance_id: uuid.UUID,
    relative_path: str,
    scope: str,
) -> str:
    payload = {
        "type": OFFICE_ACCESS_TOKEN_TYPE,
        "instance_id": str(instance_id),
        "path": relative_path,
        "scope": scope,
        "exp": datetime.now(timezone.utc) + timedelta(seconds=OFFICE_ACCESS_TOKEN_TTL_SECONDS),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _verify_office_access_token(
    token: str,
    *,
    instance_id: uuid.UUID,
    relative_path: str,
    scope: str,
) -> None:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    except JWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid office access token",
        ) from exc

    if payload.get("type") != OFFICE_ACCESS_TOKEN_TYPE:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid office access token")
    if str(payload.get("instance_id") or "") != str(instance_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Office access token instance mismatch")
    if str(payload.get("path") or "") != relative_path:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Office access token path mismatch")
    if str(payload.get("scope") or "") != scope:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Office access token scope mismatch")


def _build_office_public_url(
    request: Request,
    *,
    instance_id: uuid.UUID,
    relative_path: str,
    kind: str,
    access_token: str,
) -> str:
    encoded_path = quote(relative_path, safe="/")
    base_url = _resolve_public_base_url(request)
    return (
        f"{base_url}/api/v1/openclaw/{instance_id}/office/{kind}/{encoded_path}"
        f"?access_token={quote(access_token, safe='')}"
    )


def _build_onlyoffice_document_key(
    *,
    instance_id: uuid.UUID,
    relative_path: str,
    version_hint: str | None = None,
) -> str:
    normalized_version_hint = str(version_hint or "").strip() or "stable"
    raw = f"{instance_id}:{relative_path}:{normalized_version_hint}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:64]


def _format_onlyoffice_document_version_hint(payload: dict[str, Any] | None) -> str | None:
    if not isinstance(payload, dict):
        return None
    parts: list[str] = []
    size = payload.get("size")
    mtime = payload.get("mtime")
    if isinstance(size, (int, float)) and not isinstance(size, bool):
        parts.append(f"size={int(size)}")
    if isinstance(mtime, (int, float)) and not isinstance(mtime, bool):
        parts.append(f"mtime={float(mtime):.6f}")
    return ";".join(parts) or None


async def _resolve_onlyoffice_document_version_hint(
    db: AsyncSession,
    *,
    instance,
    host_port: int,
    container_name: str,
    relative_path: str,
) -> str | None:
    try:
        status_code, _content_type, body = await ssh_service.proxy_file_request(
            db,
            ecs_id=instance.ecs_id,
            container_name="127.0.0.1",
            container_port=host_port,
            method="GET",
            path=f"/files/{relative_path}?stat=true",
            display_name=container_name,
        )
    except Exception:
        return None
    if status_code >= 400:
        return None
    try:
        payload = json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    return _format_onlyoffice_document_version_hint(payload)


def _build_onlyoffice_editor_payload(
    *,
    request: Request,
    instance_id: uuid.UUID,
    relative_path: str,
    current_user: User,
    document_version_hint: str | None = None,
) -> dict[str, Any]:
    extension = posixpath.splitext(relative_path)[1].lstrip(".").lower()
    document_type = _resolve_onlyoffice_document_type(relative_path) or "word"
    file_token = _build_office_access_token(
        instance_id=instance_id,
        relative_path=relative_path,
        scope="file",
    )
    callback_token = _build_office_access_token(
        instance_id=instance_id,
        relative_path=relative_path,
        scope="callback",
    )
    payload: dict[str, Any] = {
        "documentType": document_type,
        "type": "desktop",
        "document": {
            "title": posixpath.basename(relative_path),
            "url": _build_office_public_url(
                request,
                instance_id=instance_id,
                relative_path=relative_path,
                kind="file",
                access_token=file_token,
            ),
            "fileType": extension or "docx",
            "key": _build_onlyoffice_document_key(
                instance_id=instance_id,
                relative_path=relative_path,
                version_hint=document_version_hint,
            ),
            "permissions": {
                "edit": True,
                "download": True,
                "print": True,
                "copy": True,
            },
        },
        "editorConfig": {
            "mode": "edit",
            "lang": "zh-CN",
            "callbackUrl": _build_office_public_url(
                request,
                instance_id=instance_id,
                relative_path=relative_path,
                kind="callback",
                access_token=callback_token,
            ),
            "user": {
                "id": str(current_user.id),
                "name": current_user.display_name or current_user.username,
            },
            "customization": {
                "autosave": True,
                "forcesave": True,
            },
        },
    }
    onlyoffice_secret = str(settings.onlyoffice_docs_jwt_secret or "").strip()
    if onlyoffice_secret:
        payload["token"] = jwt.encode(payload, onlyoffice_secret, algorithm="HS256")
    return payload


def _normalize_onlyoffice_document_key(value: str | None) -> str | None:
    normalized = str(value or "").strip()
    return normalized or None


def _register_onlyoffice_force_save_waiter(request_id: str) -> asyncio.Future[dict[str, Any]]:
    loop = asyncio.get_running_loop()
    future: asyncio.Future[dict[str, Any]] = loop.create_future()
    ONLYOFFICE_FORCE_SAVE_WAITERS[request_id] = future
    return future


def _resolve_onlyoffice_force_save_waiter(request_id: str | None, payload: dict[str, Any]) -> None:
    normalized_request_id = str(request_id or "").strip()
    if not normalized_request_id:
        return
    future = ONLYOFFICE_FORCE_SAVE_WAITERS.pop(normalized_request_id, None)
    if future and not future.done():
        future.set_result(payload)


def _discard_onlyoffice_force_save_waiter(request_id: str) -> None:
    future = ONLYOFFICE_FORCE_SAVE_WAITERS.pop(request_id, None)
    if future and not future.done():
        future.cancel()


async def _send_onlyoffice_command(payload: dict[str, Any]) -> dict[str, Any]:
    docs_base_url = _normalize_external_base_url(settings.onlyoffice_docs_base_url)
    if not docs_base_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ONLYOFFICE Docs 未配置，无法执行在线保存。",
        )

    request_body: dict[str, Any] = payload
    onlyoffice_secret = str(settings.onlyoffice_docs_jwt_secret or "").strip()
    if onlyoffice_secret:
        request_body = {
            "token": jwt.encode(payload, onlyoffice_secret, algorithm="HS256"),
        }

    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.post(f"{docs_base_url}/command", json=request_body)
            response.raise_for_status()
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="调用 ONLYOFFICE command service 失败",
        ) from exc

    try:
        response_payload = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="ONLYOFFICE command service 返回了无效响应",
        ) from exc
    if not isinstance(response_payload, dict):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="ONLYOFFICE command service 返回了无效响应",
        )
    return response_payload


async def _wait_for_onlyoffice_force_save(
    waiter: asyncio.Future[dict[str, Any]],
    *,
    db: AsyncSession,
    instance,
    host_port: int,
    container_name: str,
    relative_path: str,
    version_hint_before: str | None,
) -> dict[str, Any]:
    deadline = asyncio.get_running_loop().time() + ONLYOFFICE_FORCE_SAVE_TIMEOUT_SECONDS
    while True:
        if waiter.done():
            result = waiter.result()
            if result.get("status") in {"saved", "no_changes"}:
                return result
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(result.get("detail") or "ONLYOFFICE 保存失败"),
            )

        if version_hint_before:
            current_version_hint = await _resolve_onlyoffice_document_version_hint(
                db,
                instance=instance,
                host_port=host_port,
                container_name=container_name,
                relative_path=relative_path,
            )
            if current_version_hint and current_version_hint != version_hint_before:
                return {
                    "status": "saved",
                    "callbackStatus": None,
                }

        if asyncio.get_running_loop().time() >= deadline:
            break
        await asyncio.sleep(ONLYOFFICE_FORCE_SAVE_POLL_INTERVAL_SECONDS)

    if waiter.done():
        result = waiter.result()
        if result.get("status") in {"saved", "no_changes"}:
            return result
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(result.get("detail") or "ONLYOFFICE 保存失败"),
        )

    raise HTTPException(
        status_code=status.HTTP_504_GATEWAY_TIMEOUT,
        detail="ONLYOFFICE 保存超时，请稍后重试。",
    )


async def _download_onlyoffice_callback_document(download_url: str) -> bytes:
    try:
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
            response = await client.get(download_url)
            response.raise_for_status()
            return response.content
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to fetch ONLYOFFICE callback document",
        ) from exc


async def _write_remote_instance_file(
    db: AsyncSession,
    *,
    instance,
    host_port: int,
    container_name: str,
    relative_path: str,
    body: bytes,
    content_type: str,
) -> None:
    status_code, _resp_content_type, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="PUT",
        path=f"/files/{relative_path}",
        body=body,
        extra_headers={"Content-Type": content_type},
        display_name=container_name,
    )
    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=resp_body.decode(errors="replace"))


def _get_openclaw_container_name(instance_id: uuid.UUID) -> str:
    return f"openclaw-{_short_id(instance_id)}"


def _build_app_skills_inspect_command(
    container_name: str,
    skill_roots: list[dict[str, Any]],
) -> str:
    script = f"""
const fs = require("fs");
const roots = {json.dumps(skill_roots)};

function emit(payload) {{
  process.stdout.write(JSON.stringify(payload));
}}

function isSkippableFsError(error) {{
  const code = typeof error?.code === "string" ? error.code.toUpperCase() : "";
  const errno = typeof error?.errno === "number" ? error.errno : null;
  const message = String(error?.message || "").toLowerCase();
  return Boolean(
    error
    && (
      code === "ENOENT"
      || code === "EACCES"
      || code === "EPERM"
      || errno === -2
      || errno === -13
      || errno === -1
      || message.includes("no such file or directory")
      || message.includes("permission denied")
      || message.includes("eacces")
      || message.includes("eperm")
    )
  );
}}

function parseDescription(content) {{
  const normalized = String(content || "")
    .replace(/^\\uFEFF/, "")
    .replace(/\\r\\n/g, "\\n")
    .replace(/\\r/g, "\\n");
  const match = normalized.match(/^\\s*---\\s*\\n([\\s\\S]*?)\\n\\s*---(?:\\s*\\n|$)/);
  if (!match) return null;
  const lines = match[1].split("\\n");
  for (const line of lines) {{
    const desc = line.match(/^\\s*description\\s*:\\s*(.+?)\\s*$/);
    if (!desc) continue;
    const value = String(desc[1] || "").trim().replace(/^['"]|['"]$/g, "");
    return value || null;
  }}
  return null;
}}

function inspectSkillDirectory(fullPath, slug, scope, sourceRoot) {{
  let entryStat;
  try {{
    entryStat = fs.statSync(fullPath);
  }} catch (error) {{
    if (isSkippableFsError(error)) {{
      return null;
    }}
    throw error;
  }}
  if (!entryStat.isDirectory()) {{
    return null;
  }}
  let description = null;
  const skillMdPath = `${{fullPath}}/SKILL.md`;
  if (fs.existsSync(skillMdPath)) {{
    try {{
      description = parseDescription(fs.readFileSync(skillMdPath, "utf8"));
    }} catch (error) {{
      description = null;
    }}
  }}
  return {{
    slug,
    path: fullPath,
    updated_at: new Date(entryStat.mtimeMs).toISOString(),
    description,
    scope,
    source_root: sourceRoot,
  }};
}}

function inspectRoot(root) {{
  let stat;
  try {{
    stat = fs.statSync(root.path);
  }} catch (error) {{
    if (isSkippableFsError(error)) {{
      return {{ ...root, exists: false, entries: [] }};
    }}
    throw error;
  }}

  if (!stat.isDirectory()) {{
    return {{ ...root, exists: false, entries: [] }};
  }}

  let directoryEntries;
  try {{
    directoryEntries = fs.readdirSync(root.path, {{ withFileTypes: true }});
  }} catch (error) {{
    if (isSkippableFsError(error)) {{
      return {{ ...root, exists: false, entries: [] }};
    }}
    throw error;
  }}

  const entries = [];
  for (const entry of directoryEntries.filter((dirent) => dirent.isDirectory())) {{
    const fullPath = `${{root.path}}/${{entry.name}}`;
    if (entry.name.startsWith("@")) {{
      let namespaceEntries;
      try {{
        namespaceEntries = fs.readdirSync(fullPath, {{ withFileTypes: true }});
      }} catch (error) {{
        if (isSkippableFsError(error)) {{
          continue;
        }}
        throw error;
      }}

      const nestedEntries = namespaceEntries
        .filter((dirent) => dirent.isDirectory())
        .map((child) =>
          inspectSkillDirectory(
            `${{fullPath}}/${{child.name}}`,
            `${{entry.name}}/${{child.name}}`,
            root.scope,
            root.path,
          )
        )
        .filter(Boolean)
        .sort((left, right) => left.slug.localeCompare(right.slug));

      if (nestedEntries.length === 0) {{
        continue;
      }}
      entries.push(...nestedEntries);
      continue;
    }}

    const inspectedEntry = inspectSkillDirectory(fullPath, entry.name, root.scope, root.path);
    if (inspectedEntry) {{
      entries.push(inspectedEntry);
    }}
  }}

  entries.sort((left, right) => left.slug.localeCompare(right.slug));
  return {{ ...root, exists: true, entries }};
}}

try {{
  const inspectedRoots = roots.map((root) => inspectRoot(root));

  const mergedEntries = [];
  const seen = new Set();
  for (const root of inspectedRoots) {{
    for (const entry of root.entries) {{
      if (seen.has(entry.slug)) continue;
      seen.add(entry.slug);
      mergedEntries.push(entry);
    }}
  }}
  mergedEntries.sort((left, right) => left.slug.localeCompare(right.slug));

  const firstVisibleRoot = inspectedRoots.find((root) => root.entries.length > 0) || inspectedRoots.find((root) => root.exists);
  emit({{
    root: firstVisibleRoot ? firstVisibleRoot.path : (inspectedRoots[0]?.path || {json.dumps(APP_SKILLS_ROOT)}),
    root_exists: inspectedRoots.some((root) => root.exists),
    roots: inspectedRoots.map((root) => ({{
      scope: root.scope,
      path: root.path,
      exists: Boolean(root.exists),
    }})),
    entries: mergedEntries,
  }});
}} catch (error) {{
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
}}
""".strip()
    return (
        f"{SSH_PATH_PREFIX} && docker exec {shlex.quote(container_name)} "
        f"node -e {shlex.quote(script)}"
    )


def _raise_app_skills_command_error(stderr: str, stdout: str) -> None:
    detail = (stderr or stdout or "").strip()
    lowered = detail.lower()
    if (
        "no such container" in lowered
        or "is not running" in lowered
        or "container" in lowered and "not found" in lowered
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OpenClaw container is offline",
        )
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=f"Failed to inspect OpenClaw app skills: {(detail or 'command failed')[:500]}",
    )


def _build_openclaw_config_read_command(config_path: str) -> str:
    quoted_path = shlex.quote(config_path)
    sentinel = shlex.quote(OPENCLAW_CONFIG_MISSING_SENTINEL)
    return (
        f"{SSH_PATH_PREFIX} && "
        f"if [ -f {quoted_path} ]; then cat {quoted_path}; "
        f"else printf '%s' {sentinel}; fi"
    )


def _extract_current_agent_id(config_data: dict[str, Any]) -> str:
    agents = config_data.get("agents")
    if isinstance(agents, dict):
        agent_list = agents.get("list")
        if isinstance(agent_list, list):
            for item in agent_list:
                if isinstance(item, dict) and item.get("default"):
                    agent_id = str(item.get("id") or "").strip()
                    if agent_id:
                        return agent_id
            for item in agent_list:
                if isinstance(item, dict):
                    agent_id = str(item.get("id") or "").strip()
                    if agent_id:
                        return agent_id
    return "main"


def _normalize_posix_dir(value: str | None) -> str | None:
    normalized = str(value or "").strip()
    if not normalized:
        return None
    normalized = normalized.rstrip("/")
    return normalized or "/"


def _extract_workspace_dir(config_data: dict[str, Any]) -> str | None:
    agents = config_data.get("agents")
    defaults = agents.get("defaults") if isinstance(agents, dict) else None
    workspace = defaults.get("workspace") if isinstance(defaults, dict) else None
    return _normalize_posix_dir(str(workspace or "")) if workspace else None


def _derive_openclaw_home_from_workspace(workspace_dir: str | None) -> str | None:
    normalized = _normalize_posix_dir(workspace_dir)
    if not normalized:
        return None
    parent = posixpath.dirname(normalized)
    if posixpath.basename(parent) != ".openclaw":
        return None
    return parent


def _append_skill_root(
    roots: list[dict[str, Any]],
    seen_paths: set[str],
    *,
    scope: str,
    path: str | None,
) -> None:
    normalized = _normalize_posix_dir(path)
    if not normalized or normalized in seen_paths:
        return
    seen_paths.add(normalized)
    roots.append({"scope": scope, "path": normalized})


def _build_runtime_skill_roots(config_data: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    roots: list[dict[str, Any]] = []
    seen_paths: set[str] = set()

    workspace_dir = _extract_workspace_dir(config_data or {})
    if workspace_dir:
        _append_skill_root(
            roots,
            seen_paths,
            scope="workspace",
            path=posixpath.join(workspace_dir, "skills"),
        )

    openclaw_home = _derive_openclaw_home_from_workspace(workspace_dir)
    if openclaw_home:
        _append_skill_root(
            roots,
            seen_paths,
            scope="managed",
            path=posixpath.join(openclaw_home, "skills"),
        )

    for home in DEFAULT_OPENCLAW_HOME_CANDIDATES:
        _append_skill_root(
            roots,
            seen_paths,
            scope="workspace",
            path=posixpath.join(home, "workspace", "skills"),
        )
    for home in DEFAULT_OPENCLAW_HOME_CANDIDATES:
        _append_skill_root(
            roots,
            seen_paths,
            scope="managed",
            path=posixpath.join(home, "skills"),
        )

    _append_skill_root(
        roots,
        seen_paths,
        scope="bundled",
        path=APP_SKILLS_ROOT,
    )
    return roots


def _extract_runtime_skill_entries(
    config_data: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    runtime_entries: dict[str, dict[str, Any]] = {}
    skills = config_data.get("skills")
    entries = skills.get("entries") if isinstance(skills, dict) else None
    if not isinstance(entries, dict):
        return runtime_entries

    for raw_slug, raw_entry in entries.items():
        slug = str(raw_slug or "").strip()
        if not slug:
            continue
        if isinstance(raw_entry, bool):
            runtime_entries[slug] = {
                "enabled": bool(raw_entry),
                "config": {},
            }
            continue
        if not isinstance(raw_entry, dict):
            runtime_entries[slug] = {
                "enabled": False,
                "config": {},
            }
            continue
        raw_config = raw_entry.get("config")
        runtime_entries[slug] = {
            "enabled": bool(raw_entry.get("enabled")),
            "config": raw_config if isinstance(raw_config, dict) else {},
        }
    return runtime_entries


def _platform_install_to_response(
    inst_skill: InstanceSkill,
) -> OpenClawRuntimePlatformInstallRef:
    skill = inst_skill.skill
    release = inst_skill.release
    return OpenClawRuntimePlatformInstallRef(
        id=inst_skill.id,
        skill_id=inst_skill.skill_id,
        release_id=inst_skill.release_id,
        enabled=inst_skill.enabled,
        config=inst_skill.config or {},
        install_state=inst_skill.install_state,
        runtime_status=inst_skill.runtime_status,
        last_synced_at=inst_skill.last_synced_at,
        last_error=inst_skill.last_error,
        installed_at=inst_skill.installed_at,
        updated_at=inst_skill.updated_at,
        skill=(
            OpenClawRuntimePlatformSkillRef(
                id=skill.id,
                slug=skill.slug,
                display_name=skill.display_name,
                description=skill.description,
                category=skill.category,
                is_builtin=skill.is_builtin,
                source_type=skill.source_type,
                visibility=skill.visibility,
            )
            if skill
            else None
        ),
        release=(
            OpenClawRuntimePlatformReleaseRef(
                id=release.id,
                version=release.version,
                release_status=release.release_status,
            )
            if release
            else None
        ),
    )


async def _get_instance_and_port(
    db,
    instance_id: uuid.UUID,
    org_id,
    owner_id,
) -> tuple:
    """共用：查找实例并返回 (instance, host_port, container_name)。

    soul-agent 容器内监听端口 8081，compose 将其映射到 host_port
    (127.0.0.1:{host_port}→8081)，SSH direct-tcpip 通过 host_port 访问。
    """
    instance = await oc_svc.get_openclaw_instance(
        db,
        instance_id,
        org_id=org_id,
        owner_id=owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    if not instance.ecs_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance has no ECS assigned",
        )
    host_port = _sidecar_host_port(instance.id)
    container_name = instance.soul_agent_container_name or f"soul-agent-{str(instance.id).replace('-','')[:12]}"
    return instance, host_port, container_name


async def _inspect_instance_app_skills(
    db: AsyncSession,
    instance_id: uuid.UUID,
    current_user: User,
) -> tuple:
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, _, _ = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    container_name = _get_openclaw_container_name(instance.id)
    _, _, config_loaded, _, config_data = await _read_remote_openclaw_config(db, instance)
    command = _build_app_skills_inspect_command(
        container_name,
        _build_runtime_skill_roots(config_data if config_loaded else None),
    )
    result = await ssh_service.execute_command(
        db,
        instance.ecs_id,
        command,
        timeout=20,
    )
    if result.exit_code != 0:
        _raise_app_skills_command_error(result.stderr, result.stdout)

    raw_payload = (result.stdout or "").strip()
    if not raw_payload:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OpenClaw app skills command returned no output",
        )
    try:
        payload = json.loads(raw_payload)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Unexpected OpenClaw app skills response",
        ) from exc
    return instance, OpenClawAppSkillListResponse.model_validate(payload)


async def _read_remote_openclaw_config(
    db: AsyncSession,
    instance,
) -> tuple[str | None, bool, bool, str | None, dict[str, Any]]:
    if not instance.ecs_id:
        return None, False, False, "Instance has no ECS assigned", {}

    base_dir = await _resolve_base_dir(db, instance.ecs_id)
    config_path = f"{base_dir}/{instance.id}/config/openclaw.json"
    command = _build_openclaw_config_read_command(config_path)
    result = await ssh_service.execute_command(
        db,
        instance.ecs_id,
        command,
        timeout=20,
    )
    if result.exit_code != 0:
        detail = (result.stderr or result.stdout or "command failed").strip()
        return config_path, False, False, detail[:500], {}

    raw_payload = result.stdout or ""
    trimmed = raw_payload.strip()
    if trimmed == OPENCLAW_CONFIG_MISSING_SENTINEL:
        return config_path, False, False, None, {}
    if not trimmed:
        return config_path, True, False, "Remote openclaw.json is empty", {}

    try:
        config_data = json.loads(trimmed)
    except json.JSONDecodeError:
        return config_path, True, False, "Remote openclaw.json is not valid JSON", {}

    if not isinstance(config_data, dict):
        return config_path, True, False, "Remote openclaw.json is not a JSON object", {}
    return config_path, True, True, None, config_data


async def _read_remote_runtime_env(
    db: AsyncSession,
    instance,
) -> dict[str, str]:
    if not instance.ecs_id:
        return {}

    base_dir = await _resolve_base_dir(db, instance.ecs_id)
    runtime_env_path = f"{base_dir}/{instance.id}/{RUNTIME_ENV_NAME}"
    command = (
        f"{SSH_PATH_PREFIX} && "
        f'if test -f {shlex.quote(runtime_env_path)}; then cat {shlex.quote(runtime_env_path)}; fi'
    )
    result = await ssh_service.execute_command(
        db,
        instance.ecs_id,
        command,
        timeout=20,
    )
    if result.exit_code != 0:
        return {}
    return _parse_env_file(result.stdout or "")


async def _load_remote_openclaw_config(
    db: AsyncSession,
    instance,
) -> tuple[str | None, bool, bool, str | None, str, dict[str, dict[str, Any]]]:
    config_path, config_exists, config_loaded, config_error, config_data = await _read_remote_openclaw_config(
        db,
        instance,
    )
    if not config_loaded:
        return config_path, config_exists, config_loaded, config_error, "main", {}
    current_agent_id = _extract_current_agent_id(config_data)
    runtime_entries = _extract_runtime_skill_entries(config_data)
    return config_path, config_exists, config_loaded, config_error, current_agent_id, runtime_entries


def _upsert_runtime_skill_entry(
    config_data: dict[str, Any],
    slug: str,
    *,
    enabled: bool | None = None,
    config: dict[str, Any] | None = None,
) -> dict[str, Any]:
    skills = config_data.get("skills")
    if not isinstance(skills, dict):
        skills = {}
        config_data["skills"] = skills

    entries = skills.get("entries")
    if not isinstance(entries, dict):
        entries = {}
        skills["entries"] = entries

    raw_entry = entries.get(slug)
    entry_enabled = False
    entry_config: dict[str, Any] = {}
    if isinstance(raw_entry, bool):
        entry_enabled = raw_entry
    elif isinstance(raw_entry, dict):
        entry_enabled = bool(raw_entry.get("enabled"))
        raw_config = raw_entry.get("config")
        if isinstance(raw_config, dict):
            entry_config = raw_config

    if enabled is not None:
        entry_enabled = enabled
    if config is not None:
        entry_config = config

    next_entry = {
        "enabled": entry_enabled,
        "config": entry_config,
    }
    entries[slug] = next_entry
    return next_entry


def _normalize_runtime_skill_slug(value: str | None) -> str:
    normalized = str(value or "").strip().replace("\\", "/")
    if not normalized:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Runtime skill slug is required",
        )
    normalized = posixpath.normpath(normalized)
    if (
        normalized in {".", ".."}
        or normalized.startswith("/")
        or normalized.startswith("../")
        or "/../" in f"/{normalized}/"
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Runtime skill slug is invalid",
        )
    parts = [part for part in normalized.split("/") if part]
    if len(parts) not in {1, 2}:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Runtime skill slug must be a single slug or namespaced slug",
        )
    return normalized


def _resolve_runtime_skill_install_slug(
    body: OpenClawRuntimeSkillInstallFromUrlRequest,
    parsed_bundle: skill_bundle_service.ParsedBundleArchive,
) -> tuple[str, str]:
    namespace = str(body.namespace or "").strip().lstrip("@")
    name = str(body.name or "").strip()
    if not namespace or not name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Runtime skill install requires namespace and name",
    )
    parsed_name = str((parsed_bundle.parsed_skill_md or {}).get("slug") or "").strip()
    if parsed_name and parsed_name != name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Bundle name does not match the requested runtime skill name",
        )
    slug = _normalize_runtime_skill_slug(f"@{namespace}/{name}")
    return slug, name


def _split_runtime_skill_slug(slug: str) -> tuple[str | None, str]:
    normalized = _normalize_runtime_skill_slug(slug)
    parts = [part for part in normalized.split("/") if part]
    if len(parts) == 1:
        return None, parts[0]
    namespace, name = parts[0], parts[1]
    return namespace, name


def _build_runtime_skill_local_tree(
    *,
    skill_slug: str,
    parsed_bundle: skill_bundle_service.ParsedBundleArchive,
) -> Path:
    temp_dir = Path(tempfile.mkdtemp(prefix="openclaw-skill-home-"))
    namespace, name = _split_runtime_skill_slug(skill_slug)
    source_root = temp_dir / namespace if namespace else temp_dir
    leaf_dir = source_root / name
    leaf_dir.mkdir(parents=True, exist_ok=True)

    (leaf_dir / "SKILL.md").write_text(parsed_bundle.skill_content, encoding="utf-8")
    for bundle_file in parsed_bundle.bundle_files:
        relative_path = Path(bundle_file.path)
        target_path = leaf_dir / relative_path
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(bundle_file.body)
    return leaf_dir


async def _download_runtime_skill_bundle(download_url: str) -> bytes:
    try:
        async with httpx.AsyncClient(timeout=120.0, follow_redirects=True) as client:
            response = await client.get(download_url)
            response.raise_for_status()
            return response.content
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to download runtime skill bundle",
        ) from exc


async def _sync_runtime_skill_bundle_to_workspace(
    db: AsyncSession,
    instance,
    *,
    skill_slug: str,
    parsed_bundle: skill_bundle_service.ParsedBundleArchive,
) -> str:
    base_dir = await deploy_svc._resolve_base_dir(db, instance.ecs_id)
    workspace_skills_dir = f"{base_dir}/{instance.id}/workspace/skills"
    namespace, name = _split_runtime_skill_slug(skill_slug)
    if namespace is None:
        remote_namespace_dir = workspace_skills_dir
        remote_skill_dir = f"{workspace_skills_dir}/{name}"
    else:
        remote_namespace_dir = f"{workspace_skills_dir}/{namespace}"
        remote_skill_dir = f"{remote_namespace_dir}/{name}"
    prepare_cmd = (
        f"{SSH_PATH_PREFIX} && "
        f"mkdir -p {shlex.quote(remote_namespace_dir)} && "
        f"rm -rf {shlex.quote(remote_skill_dir)}"
    )
    result = await deploy_svc._deploy_execute_command(db, instance.ecs_id, prepare_cmd, timeout=30)
    if result.exit_code != 0:
        raise RuntimeError(f"runtime skill workspace prep failed for {skill_slug}: {result.stderr[-300:]}")

    skill_root = _build_runtime_skill_local_tree(skill_slug=skill_slug, parsed_bundle=parsed_bundle)
    try:
        await deploy_svc._deploy_upload_directory(db, instance.ecs_id, str(skill_root), remote_namespace_dir)
        chown_cmd = (
            f"{SSH_PATH_PREFIX} && "
            f"(chown -R 1000:1000 {shlex.quote(remote_skill_dir)} 2>/dev/null || true)"
        )
        chown_result = await deploy_svc._deploy_execute_command(db, instance.ecs_id, chown_cmd, timeout=30)
        if chown_result.exit_code != 0:
            raise RuntimeError(
                f"runtime skill workspace ownership sync failed for {skill_slug}: {chown_result.stderr[-300:]}"
            )
    finally:
        try:
            import shutil

            shutil.rmtree(skill_root.parent, ignore_errors=True)
        except Exception:
            pass
    return remote_skill_dir


async def _remove_runtime_skill_workspace_copy(
    db: AsyncSession,
    instance,
    *,
    skill_slug: str,
) -> str:
    base_dir = await deploy_svc._resolve_base_dir(db, instance.ecs_id)
    namespace, name = _split_runtime_skill_slug(skill_slug)
    if namespace is None:
        remote_namespace_dir = f"{base_dir}/{instance.id}/workspace/skills"
        remote_skill_dir = f"{remote_namespace_dir}/{name}"
    else:
        remote_namespace_dir = f"{base_dir}/{instance.id}/workspace/skills/{namespace}"
        remote_skill_dir = f"{remote_namespace_dir}/{name}"
    cleanup_cmd = (
        f"{SSH_PATH_PREFIX} && "
        f"rm -rf {shlex.quote(remote_skill_dir)} && "
        f"rmdir {shlex.quote(remote_namespace_dir)} 2>/dev/null || true"
    )
    result = await deploy_svc._deploy_execute_command(db, instance.ecs_id, cleanup_cmd, timeout=30)
    if result.exit_code != 0:
        raise RuntimeError(f"runtime skill workspace cleanup failed for {skill_slug}: {result.stderr[-300:]}")
    return remote_skill_dir


def _runtime_skill_entry_from_app_entry(
    entry,
) -> OpenClawRuntimeSkillEntry:
    return OpenClawRuntimeSkillEntry(
        slug=entry.slug,
        path=entry.path,
        updated_at=entry.updated_at,
        description=entry.description,
        scope=entry.scope,
        source_root=entry.source_root,
        enabled=False,
        config={},
        platform_install=None,
    )


async def _load_runtime_skill_platform_install(
    db: AsyncSession,
    *,
    instance_id: uuid.UUID,
    normalized_slug: str,
):
    result = await db.execute(
        select(InstanceSkill)
        .options(
            selectinload(InstanceSkill.skill),
            selectinload(InstanceSkill.release),
        )
        .join(Skill, InstanceSkill.skill_id == Skill.id)
        .where(
            InstanceSkill.instance_id == instance_id,
            Skill.slug == normalized_slug,
        )
        .order_by(InstanceSkill.installed_at.desc())
    )
    return result.scalars().first()


@router.get("/{instance_id}/files")
@router.get("/{instance_id}/files/{path:path}")
async def get_instance_files(
    instance_id: uuid.UUID,
    path: str = "",
    download: bool = False,
    stat: bool = False,
    include_meta: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Proxy a GET request to the soul-agent fileserver for this instance."""
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    file_path = f"/files/{path}" if path else "/files"
    query = urlencode(
        {k: "true" for k, v in {"download": download, "stat": stat}.items() if v}
    )
    if query:
        file_path = f"{file_path}?{query}"

    status_code, content_type, body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="GET",
        path=file_path,
        display_name=container_name,
    )

    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=body.decode(errors="replace"))

    if include_meta and path and not download and not stat:
        stat_payload = await _read_remote_instance_file_stat(
            db,
            instance=instance,
            host_port=host_port,
            container_name=container_name,
            relative_path=path,
        )
        if not bool(stat_payload.get("is_dir")) and _is_textual_content_type(content_type):
            try:
                content = body.decode("utf-8")
            except UnicodeDecodeError:
                pass
            else:
                payload = OpenClawRemoteTextFileResponse(
                    path=path,
                    content=content,
                    size=int(stat_payload.get("size") or len(body)),
                    updated_at=_coerce_remote_file_updated_at(stat_payload.get("mtime")),
                    version_token=_build_remote_text_file_version_token(body=body, stat_payload=stat_payload),
                    content_type=_normalize_content_type(content_type) or "text/plain",
                )
                return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))

    return Response(content=body, media_type=content_type, status_code=status_code)


@router.get("/{instance_id}/app-skills", response_model=OpenClawAppSkillListResponse)
async def list_instance_app_skills(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List discovered runtime skill directories across workspace, managed, and bundled roots."""
    _, payload = await _inspect_instance_app_skills(db, instance_id, current_user)
    return payload


@router.get("/{instance_id}/runtime-skills", response_model=OpenClawRuntimeSkillListResponse)
async def list_instance_runtime_skills(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Return discovered runtime skills merged with current agent enabled state and platform installs."""
    instance, app_skills = await _inspect_instance_app_skills(db, instance_id, current_user)
    (
        config_path,
        config_exists,
        config_loaded,
        config_error,
        current_agent_id,
        runtime_entries,
    ) = await _load_remote_openclaw_config(db, instance)

    result = await db.execute(
        select(InstanceSkill)
        .options(
            selectinload(InstanceSkill.skill),
            selectinload(InstanceSkill.release),
        )
        .where(InstanceSkill.instance_id == instance_id)
        .order_by(InstanceSkill.installed_at.desc())
    )
    platform_installs = result.scalars().all()
    platform_installs_by_slug: dict[str, InstanceSkill] = {}
    for inst_skill in platform_installs:
        slug = str(inst_skill.skill.slug if inst_skill.skill else "").strip()
        if slug and slug not in platform_installs_by_slug:
            platform_installs_by_slug[slug] = inst_skill

    app_skill_slugs = {entry.slug for entry in app_skills.entries}
    entries: list[OpenClawRuntimeSkillEntry] = []
    for app_entry in app_skills.entries:
        runtime_state = runtime_entries.get(app_entry.slug, {})
        platform_install = platform_installs_by_slug.get(app_entry.slug)
        entries.append(
            OpenClawRuntimeSkillEntry(
                slug=app_entry.slug,
                path=app_entry.path,
                updated_at=app_entry.updated_at,
                description=app_entry.description,
                scope=app_entry.scope,
                source_root=app_entry.source_root,
                enabled=bool(runtime_state.get("enabled")),
                config=runtime_state.get("config") if isinstance(runtime_state.get("config"), dict) else {},
                platform_install=(
                    _platform_install_to_response(platform_install)
                    if platform_install
                    else None
                ),
            )
        )

    mismatches: list[OpenClawRuntimeSkillMismatch] = []
    for slug, platform_install in platform_installs_by_slug.items():
        if slug in app_skill_slugs:
            continue
        runtime_state = runtime_entries.get(slug, {})
        mismatches.append(
            OpenClawRuntimeSkillMismatch(
                slug=slug,
                reason="平台安装记录存在，但当前运行时技能目录中不存在该技能目录。",
                enabled=bool(runtime_state.get("enabled")),
                config=runtime_state.get("config") if isinstance(runtime_state.get("config"), dict) else {},
                platform_install=_platform_install_to_response(platform_install),
            )
        )

    return OpenClawRuntimeSkillListResponse(
        root=app_skills.root,
        root_exists=app_skills.root_exists,
        roots=app_skills.roots,
        current_agent_id=current_agent_id,
        config_path=config_path,
        config_exists=config_exists,
        config_loaded=config_loaded,
        config_error=config_error,
        entries=entries,
        mismatches=mismatches,
    )


@router.post(
    "/{instance_id}/runtime-skills/install-from-url",
    response_model=OpenClawRuntimeSkillEntry,
)
async def install_runtime_skill_from_url(
    instance_id: uuid.UUID,
    body: OpenClawRuntimeSkillInstallFromUrlRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, _, _ = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    bundle_bytes = await _download_runtime_skill_bundle(body.download_url)
    parsed_bundle = skill_bundle_service.parse_bundle_archive(
        filename=posixpath.basename(body.download_url) or "runtime-skill.zip",
        body=bundle_bytes,
    )

    skill_slug, _skill_name = _resolve_runtime_skill_install_slug(body, parsed_bundle)
    parsed_version = str((parsed_bundle.parsed_skill_md or {}).get("version") or "").strip()
    requested_version = str(body.version or "").strip()
    if requested_version and parsed_version and requested_version != parsed_version:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Bundle version does not match the requested runtime skill version",
        )

    await _sync_runtime_skill_bundle_to_workspace(
        db,
        instance,
        skill_slug=skill_slug,
        parsed_bundle=parsed_bundle,
    )
    _, app_skills = await _inspect_instance_app_skills(db, instance_id, current_user)
    app_entry = next((entry for entry in app_skills.entries if entry.slug == skill_slug), None)
    if not app_entry:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Installed runtime skill could not be discovered after sync",
        )
    return _runtime_skill_entry_from_app_entry(app_entry)


@router.delete("/{instance_id}/runtime-skills/{slug:path}")
async def uninstall_runtime_skill(
    instance_id: uuid.UUID,
    slug: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    normalized_slug = _normalize_runtime_skill_slug(slug)
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, _, _ = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    platform_install = await _load_runtime_skill_platform_install(
        db,
        instance_id=instance_id,
        normalized_slug=normalized_slug,
    )
    if platform_install:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Runtime skill is platform-installed and must be uninstalled through the platform skill flow.",
        )
    await _remove_runtime_skill_workspace_copy(
        db,
        instance,
        skill_slug=normalized_slug,
    )
    return {"ok": True, "slug": normalized_slug}


@router.patch("/{instance_id}/runtime-skills/{slug:path}", response_model=OpenClawRuntimeSkillEntry)
async def update_instance_runtime_skill(
    instance_id: uuid.UUID,
    slug: str,
    body: OpenClawRuntimeSkillUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    normalized_slug = _normalize_runtime_skill_slug(slug)

    instance, app_skills = await _inspect_instance_app_skills(db, instance_id, current_user)
    app_entry = next((entry for entry in app_skills.entries if entry.slug == normalized_slug), None)
    if not app_entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Runtime skill not found in /app/skills")

    config_path, config_exists, config_loaded, config_error, config_data = await _read_remote_openclaw_config(
        db,
        instance,
    )
    if not config_loaded:
        detail = config_error or (
            "Remote openclaw.json is missing" if not config_exists else "Remote openclaw.json is not ready"
        )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)

    updated_entry = _upsert_runtime_skill_entry(
        config_data,
        normalized_slug,
        enabled=body.enabled,
        config=body.config,
    )
    if app_entry.scope == "bundled":
        config_svc.save_bundled_skill_entry(
            instance,
            normalized_slug,
            enabled=bool(updated_entry.get("enabled")),
            config=updated_entry.get("config") if isinstance(updated_entry.get("config"), dict) else {},
        )
    remote_runtime_env = await _read_remote_runtime_env(db, instance)
    remote_path, remote_error = await sync_effective_openclaw_config_to_remote(
        db,
        instance,
        config_data,
        seed_runtime_env=remote_runtime_env,
    )
    if remote_error:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=remote_error)
    if not remote_path:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Failed to sync runtime skill config")

    instance_id_str = str(instance_id)
    if bridge_pool.is_connected(instance_id_str):
        try:
            await bridge_pool.send_to_instance(
                instance_id_str,
                {
                    "type": "event",
                    "event": "skill.config",
                    "slug": normalized_slug,
                    "release_id": None,
                    "enabled": bool(updated_entry.get("enabled")),
                    "config": updated_entry.get("config") if isinstance(updated_entry.get("config"), dict) else {},
                },
            )
        except Exception:
            pass

    platform_install = await _load_runtime_skill_platform_install(
        db,
        instance_id=instance_id,
        normalized_slug=normalized_slug,
    )
    return OpenClawRuntimeSkillEntry(
        slug=app_entry.slug,
        path=app_entry.path,
        updated_at=app_entry.updated_at,
        description=app_entry.description,
        scope=app_entry.scope,
        source_root=app_entry.source_root,
        enabled=bool(updated_entry.get("enabled")),
        config=updated_entry.get("config") if isinstance(updated_entry.get("config"), dict) else {},
        platform_install=(
            _platform_install_to_response(platform_install)
            if platform_install
            else None
        ),
    )


@router.get("/{instance_id}/office/config/{path:path}")
async def get_instance_office_editor_config(
    instance_id: uuid.UUID,
    path: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    normalized_path = _normalize_office_relative_path(path)
    if not _resolve_onlyoffice_document_type(normalized_path):
        return {
            "mode": "fallback",
            "docsBaseUrl": None,
            "config": None,
            "fallbackReason": "当前在线编辑仅支持 Word、表格、演示文档（含 WPS 兼容格式）。",
        }

    docs_base_url = _normalize_external_base_url(settings.onlyoffice_docs_base_url)
    if not docs_base_url:
        return {
            "mode": "fallback",
            "docsBaseUrl": None,
            "config": None,
            "fallbackReason": "ONLYOFFICE Docs 未配置，已回退到桌面版打开。",
        }

    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    document_version_hint = await _resolve_onlyoffice_document_version_hint(
        db,
        instance=instance,
        host_port=host_port,
        container_name=container_name,
        relative_path=normalized_path,
    )

    return {
        "mode": "online",
        "docsBaseUrl": docs_base_url,
        "config": _build_onlyoffice_editor_payload(
            request=request,
            instance_id=instance_id,
            relative_path=normalized_path,
            current_user=current_user,
            document_version_hint=document_version_hint,
        ),
        "fallbackReason": None,
    }


@router.get("/{instance_id}/office/file/{path:path}")
async def get_instance_office_editor_file(
    instance_id: uuid.UUID,
    path: str,
    access_token: str,
    db: AsyncSession = Depends(get_db),
):
    normalized_path = _normalize_office_relative_path(path)
    _verify_office_access_token(
        access_token,
        instance_id=instance_id,
        relative_path=normalized_path,
        scope="file",
    )
    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        None,
        None,
    )
    status_code, content_type, body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="GET",
        path=f"/files/{normalized_path}",
        display_name=container_name,
    )
    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=body.decode(errors="replace"))
    return Response(content=body, media_type=content_type, status_code=status_code)


@router.post("/{instance_id}/office/forcesave/{path:path}")
async def force_save_instance_office_document(
    instance_id: uuid.UUID,
    path: str,
    payload: OfficeForceSaveRequest | None = None,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    normalized_path = _normalize_office_relative_path(path)
    if not _resolve_onlyoffice_document_type(normalized_path):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="当前文件不是受支持的在线 Office 文档",
        )

    docs_base_url = _normalize_external_base_url(settings.onlyoffice_docs_base_url)
    if not docs_base_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ONLYOFFICE Docs 未配置，无法执行在线保存。",
        )

    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    version_hint_before = await _resolve_onlyoffice_document_version_hint(
        db,
        instance=instance,
        host_port=host_port,
        container_name=container_name,
        relative_path=normalized_path,
    )
    document_key = _normalize_onlyoffice_document_key(payload.document_key if payload else None)
    if not document_key:
        document_key = _build_onlyoffice_document_key(
            instance_id=instance_id,
            relative_path=normalized_path,
            version_hint=version_hint_before,
        )

    request_id = uuid.uuid4().hex
    waiter = _register_onlyoffice_force_save_waiter(request_id)
    try:
        command_response = await _send_onlyoffice_command(
            {
                "c": "forcesave",
                "key": document_key,
                "userdata": request_id,
            }
        )
        error_code = int(command_response.get("error") or 0)
        if error_code == 4:
            return {
                "ok": True,
                "status": "no_changes",
                "callbackStatus": None,
            }
        if error_code != 0:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"ONLYOFFICE 强制保存失败，错误码 {error_code}",
            )
        result = await _wait_for_onlyoffice_force_save(
            waiter,
            db=db,
            instance=instance,
            host_port=host_port,
            container_name=container_name,
            relative_path=normalized_path,
            version_hint_before=version_hint_before,
        )
        return {
            "ok": True,
            "status": "no_changes" if result.get("status") == "no_changes" else "saved",
            "callbackStatus": result.get("callbackStatus"),
        }
    finally:
        _discard_onlyoffice_force_save_waiter(request_id)


@router.post("/{instance_id}/office/callback/{path:path}")
async def callback_instance_office_editor(
    instance_id: uuid.UUID,
    path: str,
    request: Request,
    access_token: str,
    db: AsyncSession = Depends(get_db),
):
    normalized_path = _normalize_office_relative_path(path)
    _verify_office_access_token(
        access_token,
        instance_id=instance_id,
        relative_path=normalized_path,
        scope="callback",
    )

    raw_payload = await request.json()
    payload = raw_payload if isinstance(raw_payload, dict) else {}
    callback_status = int(payload.get("status") or 0)
    download_url = str(payload.get("url") or "").strip()
    request_id = str(payload.get("userdata") or "").strip()

    if callback_status in ONLYOFFICE_CALLBACK_FAILED_STATUSES:
        _resolve_onlyoffice_force_save_waiter(
            request_id,
            {
                "status": "error",
                "callbackStatus": callback_status,
                "detail": "ONLYOFFICE 强制保存失败，请稍后重试。",
            },
        )
        return {"error": 0}

    if callback_status == 4:
        _resolve_onlyoffice_force_save_waiter(
            request_id,
            {
                "status": "no_changes",
                "callbackStatus": callback_status,
            },
        )
        return {"error": 0}

    if callback_status not in ONLYOFFICE_CALLBACK_SAVE_STATUSES or not download_url:
        return {"error": 0}

    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        None,
        None,
    )

    try:
        body = await _download_onlyoffice_callback_document(download_url)
        await _write_remote_instance_file(
            db,
            instance=instance,
            host_port=host_port,
            container_name=container_name,
            relative_path=normalized_path,
            body=body,
            content_type="application/octet-stream",
        )
    except HTTPException:
        _resolve_onlyoffice_force_save_waiter(
            request_id,
            {
                "status": "error",
                "callbackStatus": callback_status,
                "detail": "ONLYOFFICE 回调写入远程文档失败。",
            },
        )
        return JSONResponse({"error": 1}, status_code=status.HTTP_200_OK)

    _resolve_onlyoffice_force_save_waiter(
        request_id,
        {
            "status": "saved",
            "callbackStatus": callback_status,
        },
    )
    return {"error": 0}


@router.put("/{instance_id}/files/{path:path}")
async def put_instance_file(
    instance_id: uuid.UUID,
    path: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Proxy a PUT request to write a file via the soul-agent fileserver."""
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    content_type_header = request.headers.get("content-type", "text/plain")
    normalized_content_type = _normalize_content_type(content_type_header)

    if normalized_content_type == "application/json":
        raw_body = await request.body()
        try:
            payload = OpenClawRemoteTextFileWriteRequest.model_validate_json(raw_body)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Invalid structured remote text file payload",
            ) from exc

        current_snapshot = await _read_remote_instance_text_snapshot(
            db,
            instance=instance,
            host_port=host_port,
            container_name=container_name,
            relative_path=path,
            missing_ok=True,
        )
        current_version_token = current_snapshot["version_token"] if current_snapshot else None
        base_version_token = _normalize_optional_version_token(payload.base_version_token)

        if not payload.force and base_version_token != current_version_token:
            conflict = OpenClawRemoteFileConflictResponse(
                current_version_token=current_version_token,
                remote_updated_at=(current_snapshot or {}).get("updated_at"),
                remote_size=(current_snapshot or {}).get("size"),
            )
            return JSONResponse(
                status_code=status.HTTP_409_CONFLICT,
                content=conflict.model_dump(mode="json"),
            )

        text_body = payload.content.encode("utf-8")
        await _write_remote_instance_file(
            db,
            instance=instance,
            host_port=host_port,
            container_name=container_name,
            relative_path=path,
            body=text_body,
            content_type="text/plain; charset=utf-8",
        )
        saved_stat = await _read_remote_instance_file_stat(
            db,
            instance=instance,
            host_port=host_port,
            container_name=container_name,
            relative_path=path,
        )
        response_payload = OpenClawRemoteTextFileWriteResponse(
            path=path,
            size=int(saved_stat.get("size") or len(text_body)),
            updated_at=_coerce_remote_file_updated_at(saved_stat.get("mtime")),
            version_token=_build_remote_text_file_version_token(body=text_body, stat_payload=saved_stat),
        )
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=response_payload.model_dump(mode="json"),
        )

    content_length_header = request.headers.get("content-length")
    parsed_content_length: int | None = None
    if content_length_header:
        try:
            parsed_content_length = max(0, int(content_length_header))
        except ValueError:
            parsed_content_length = None

    if parsed_content_length is None:
        body: bytes | Any = await request.body()
        parsed_content_length = len(body)
    else:
        body = request.stream()

    status_code, resp_content_type, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="PUT",
        path=f"/files/{path}",
        body=body,
        content_length=parsed_content_length,
        extra_headers={"Content-Type": content_type_header},
        display_name=container_name,
    )

    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=resp_body.decode(errors="replace"))

    return Response(content=resp_body, media_type=resp_content_type, status_code=status_code)


@router.post("/{instance_id}/files/{path:path}")
async def create_instance_dir(
    instance_id: uuid.UUID,
    path: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Proxy a POST request to create a directory via the soul-agent fileserver."""
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )

    status_code, resp_content_type, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="POST",
        path=f"/files/{path}",
        display_name=container_name,
    )

    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=resp_body.decode(errors="replace"))

    return Response(content=resp_body, media_type=resp_content_type, status_code=status_code)


@router.patch("/{instance_id}/files/{path:path}")
async def rename_instance_file(
    instance_id: uuid.UUID,
    path: str,
    body: RenameRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Proxy a PATCH request to rename/move a file via the soul-agent fileserver."""
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    req_body = json.dumps({"new_path": body.new_path}).encode("utf-8")

    status_code, resp_content_type, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="PATCH",
        path=f"/files/{path}",
        body=req_body,
        extra_headers={"Content-Type": "application/json"},
        display_name=container_name,
    )

    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=resp_body.decode(errors="replace"))

    return Response(content=resp_body, media_type=resp_content_type, status_code=status_code)


@router.delete("/{instance_id}/files/{path:path}")
async def delete_instance_file(
    instance_id: uuid.UUID,
    path: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Proxy a DELETE request to remove a file via the soul-agent fileserver."""
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, host_port, container_name = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )

    status_code, resp_content_type, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="DELETE",
        path=f"/files/{path}",
        display_name=container_name,
    )

    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=resp_body.decode(errors="replace"))

    return Response(content=resp_body, media_type=resp_content_type, status_code=status_code)
