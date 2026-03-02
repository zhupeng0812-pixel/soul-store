"""File relay API: proxy HTTP requests to soul-agent sidecar containers via SSH direct-tcpip."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.services import openclaw_service as oc_svc
from app.services import ssh_service

SOUL_AGENT_PORT = 8081

router = APIRouter(prefix="/openclaw", tags=["openclaw-files"])


def _short_id(uid: uuid.UUID) -> str:
    return str(uid).replace("-", "")[:12]


@router.get("/{instance_id}/files")
@router.get("/{instance_id}/files/{path:path}")
async def get_instance_files(
    instance_id: uuid.UUID,
    path: str = "",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Proxy a GET request to the soul-agent fileserver for this instance."""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    if not instance.ecs_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance has no ECS assigned",
        )

    container_name = instance.soul_agent_container_name or f"soul-agent-{_short_id(instance.id)}"
    file_path = f"/files/{path}" if path else "/files"

    status_code, content_type, body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name=container_name,
        container_port=SOUL_AGENT_PORT,
        method="GET",
        path=file_path,
    )

    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=body.decode(errors="replace"))

    return Response(content=body, media_type=content_type, status_code=status_code)


@router.put("/{instance_id}/files/{path:path}")
async def put_instance_file(
    instance_id: uuid.UUID,
    path: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Proxy a PUT request to write a file via the soul-agent fileserver."""
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    if not instance.ecs_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance has no ECS assigned",
        )

    container_name = instance.soul_agent_container_name or f"soul-agent-{_short_id(instance.id)}"
    body = await request.body()
    content_type_header = request.headers.get("content-type", "text/plain")

    status_code, resp_content_type, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name=container_name,
        container_port=SOUL_AGENT_PORT,
        method="PUT",
        path=f"/files/{path}",
        body=body,
        extra_headers={"Content-Type": content_type_header},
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
    org_id = None if current_user.type == "superadmin" else current_user.org_id
    instance = await oc_svc.get_openclaw_instance(db, instance_id, org_id=org_id)
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")
    if not instance.ecs_id:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance has no ECS assigned",
        )

    container_name = instance.soul_agent_container_name or f"soul-agent-{_short_id(instance.id)}"

    status_code, resp_content_type, resp_body = await ssh_service.proxy_file_request(
        db,
        ecs_id=instance.ecs_id,
        container_name=container_name,
        container_port=SOUL_AGENT_PORT,
        method="DELETE",
        path=f"/files/{path}",
    )

    if status_code >= 400:
        raise HTTPException(status_code=status_code, detail=resp_body.decode(errors="replace"))

    return Response(content=resp_body, media_type=resp_content_type, status_code=status_code)
