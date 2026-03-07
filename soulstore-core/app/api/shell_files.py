"""壳文件中继：将请求代理到 Soul-Agent File API"""
import uuid

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.access import org_scope, owner_scope
from app.auth.deps import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.services import shell_service as svc

router = APIRouter(prefix="/shells", tags=["shell-files"])


def _file_service_base(shell) -> str:
    ep = shell.endpoints or {}
    base = ep.get("file_service") or ep.get("api")
    if not base:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Shell has no file_service endpoint",
        )
    return base.rstrip("/")


@router.get("/{shell_id}/files")
async def list_shell_files(
    shell_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shell = await svc.get_shell(
        db,
        shell_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    base = _file_service_base(shell)
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(f"{base}/files")
    if r.status_code >= 400:
        raise HTTPException(status_code=r.status_code, detail=r.text)
    return r.json() if r.headers.get("content-type", "").startswith("application/json") else {"paths": []}


@router.get("/{shell_id}/files/{path:path}")
async def get_shell_file(
    shell_id: uuid.UUID,
    path: str,
    request: Request,
    download: bool = False,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shell = await svc.get_shell(
        db,
        shell_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    base = _file_service_base(shell)
    url = f"{base}/files/{path}"
    if download:
        url += "?download=true"
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.get(url)
    if r.status_code >= 400:
        raise HTTPException(status_code=r.status_code, detail=r.text[:500])
    if download or "application/octet-stream" in r.headers.get("content-type", ""):
        from fastapi.responses import Response
        return Response(content=r.content, media_type=r.headers.get("content-type", "application/octet-stream"))
    return r.json() if "application/json" in r.headers.get("content-type", "") else r.text


@router.put("/{shell_id}/files/{path:path}")
async def put_shell_file(
    shell_id: uuid.UUID,
    path: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shell = await svc.get_shell(
        db,
        shell_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    base = _file_service_base(shell)
    body = await request.body()
    async with httpx.AsyncClient(timeout=60.0) as client:
        r = await client.put(f"{base}/files/{path}", content=body)
    if r.status_code >= 400:
        raise HTTPException(status_code=r.status_code, detail=r.text[:500])
    return r.json() if r.content else {"ok": True}


@router.delete("/{shell_id}/files/{path:path}")
async def delete_shell_file(
    shell_id: uuid.UUID,
    path: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    shell = await svc.get_shell(
        db,
        shell_id,
        org_id=org_scope(current_user),
        owner_id=owner_scope(current_user),
    )
    if not shell:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shell not found")
    base = _file_service_base(shell)
    async with httpx.AsyncClient(timeout=30.0) as client:
        r = await client.delete(f"{base}/files/{path}")
    if r.status_code >= 400:
        raise HTTPException(status_code=r.status_code, detail=r.text[:500])
    return r.json() if r.content else {"ok": True}
