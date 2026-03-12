"""File relay API: proxy HTTP requests to soul-agent sidecar containers via SSH direct-tcpip."""
import json
import shlex
import uuid
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope, owner_scope
from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.openclaw_runtime import OpenClawAppSkillListResponse
from app.services import openclaw_service as oc_svc
from app.services import ssh_service
from app.services.deploy_service import SSH_PATH_PREFIX, _short_id, _sidecar_host_port

router = APIRouter(prefix="/openclaw", tags=["openclaw-files"])

APP_SKILLS_ROOT = "/app/skills"


class RenameRequest(BaseModel):
    new_path: str


def _get_openclaw_container_name(instance_id: uuid.UUID) -> str:
    return f"openclaw-{_short_id(instance_id)}"


def _build_app_skills_inspect_command(
    container_name: str,
    skills_root: str = APP_SKILLS_ROOT,
) -> str:
    script = f"""
const fs = require("fs");
const root = {json.dumps(skills_root)};

function emit(payload) {{
  process.stdout.write(JSON.stringify(payload));
}}

try {{
  let stat;
  try {{
    stat = fs.statSync(root);
  }} catch (error) {{
    if (error && error.code === "ENOENT") {{
      emit({{ root, root_exists: false, entries: [] }});
      process.exit(0);
    }}
    throw error;
  }}

  if (!stat.isDirectory()) {{
    emit({{ root, root_exists: false, entries: [] }});
    process.exit(0);
  }}

  const entries = fs
    .readdirSync(root, {{ withFileTypes: true }})
    .filter((entry) => entry.isDirectory())
    .map((entry) => {{
      const fullPath = `${{root}}/${{entry.name}}`;
      const entryStat = fs.statSync(fullPath);
      return {{
        slug: entry.name,
        path: fullPath,
        updated_at: new Date(entryStat.mtimeMs).toISOString(),
      }};
    }})
    .sort((left, right) => left.slug.localeCompare(right.slug));

  emit({{ root, root_exists: true, entries }});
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


@router.get("/{instance_id}/files")
@router.get("/{instance_id}/files/{path:path}")
async def get_instance_files(
    instance_id: uuid.UUID,
    path: str = "",
    download: bool = False,
    stat: bool = False,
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

    return Response(content=body, media_type=content_type, status_code=status_code)


@router.get("/{instance_id}/app-skills", response_model=OpenClawAppSkillListResponse)
async def list_instance_app_skills(
    instance_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List top-level skill directories from the OpenClaw container's /app/skills root."""
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance, _, _ = await _get_instance_and_port(
        db,
        instance_id,
        scoped_org_id,
        scoped_owner_id,
    )
    container_name = _get_openclaw_container_name(instance.id)
    command = _build_app_skills_inspect_command(container_name)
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
    return OpenClawAppSkillListResponse.model_validate(payload)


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
    body = await request.body()
    content_type_header = request.headers.get("content-type", "text/plain")

    status_code, resp_content_type, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name="127.0.0.1",
        container_port=host_port,
        method="PUT",
        path=f"/files/{path}",
        body=body,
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
