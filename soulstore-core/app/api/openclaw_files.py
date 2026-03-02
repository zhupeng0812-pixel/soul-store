"""File relay API: proxy HTTP requests to soul-agent sidecar containers via SSH direct-tcpip."""
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.services import openclaw_service as oc_svc
from app.services import ssh_service
from app.services.deploy_service import _sidecar_host_port

router = APIRouter(prefix="/openclaw", tags=["openclaw-files"])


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

    # Proxy via SSH direct-tcpip to the mapped host port on 127.0.0.1.
    # Container DNS names (soul-agent-xxx) are only resolvable inside Docker's
    # internal network — the Docker host's sshd cannot resolve them.  The
    # sidecar compose block maps 127.0.0.1:{host_port}→8081 so the host can
    # reach it without Docker name resolution.
    host_port = _sidecar_host_port(instance.id)
    container_name = instance.soul_agent_container_name or f"soul-agent-{str(instance.id).replace('-','')[:12]}"
    file_path = f"/files/{path}" if path else "/files"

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

    host_port = _sidecar_host_port(instance.id)
    container_name = instance.soul_agent_container_name or f"soul-agent-{str(instance.id).replace('-','')[:12]}"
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

    host_port = _sidecar_host_port(instance.id)
    container_name = instance.soul_agent_container_name or f"soul-agent-{str(instance.id).replace('-','')[:12]}"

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
