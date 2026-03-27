"""File API routes: GET/PUT/POST/PATCH/DELETE /files."""
import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Request, status
from fastapi.responses import FileResponse, PlainTextResponse
from pydantic import BaseModel

from soul_agent.fileserver.sandbox import list_roots, list_dir, resolve_allowed_path


class RenameRequest(BaseModel):
    new_path: str

router = APIRouter()

PUBLIC_DIR_MODE = 0o777
PUBLIC_FILE_MODE = 0o666


def _ensure_public_mode(path: Path, required_mode: int) -> None:
    """Ensure at least required bits are writable/readable by all users."""
    if not path.exists():
        return
    try:
        st = path.stat()
        current_mode = st.st_mode & 0o777
        target_mode = current_mode | required_mode
        if current_mode != target_mode:
            path.chmod((st.st_mode & ~0o777) | target_mode)
    except OSError:
        # Best-effort only; permission failures should surface on actual I/O ops.
        pass


def _to_int_mode(value: str | None, default: int) -> int:
    if not value:
        return default
    try:
        return int(value, 8)
    except ValueError:
        return default


def get_root_paths(request: Request) -> list[str]:
    root_paths = getattr(request.app.state, "file_root_paths", None) or ["~/.openclaw"]
    return [str(p) for p in root_paths]


@router.get("/files")
async def list_root(request: Request):
    """List allowed root directories."""
    roots = get_root_paths(request)
    return {"paths": list_roots(roots)}


@router.get("/files/{path:path}")
async def get_file(request: Request, path: str, download: bool = False, stat: bool = False):
    """List directory or return file content."""
    roots = get_root_paths(request)
    if stat:
        abs_path = resolve_allowed_path(roots, path)
        if abs_path is None or not abs_path.exists():
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
        s = abs_path.stat()
        return {"path": path, "size": s.st_size, "mtime": s.st_mtime, "is_dir": abs_path.is_dir()}
    abs_path = resolve_allowed_path(roots, path)
    if abs_path is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path not allowed")
    if not abs_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if abs_path.is_dir():
        return {"type": "dir", "entries": list_dir(abs_path)}
    if download:
        return FileResponse(abs_path, filename=abs_path.name)
    try:
        content = abs_path.read_text(encoding="utf-8")
        return PlainTextResponse(content)
    except UnicodeDecodeError:
        return FileResponse(abs_path, media_type="application/octet-stream")


@router.put("/files/{path:path}")
async def put_file(request: Request, path: str):
    """Upload or overwrite file."""
    roots = get_root_paths(request)
    abs_path = resolve_allowed_path(roots, path)
    if abs_path is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path not allowed")
    max_mb = getattr(request.app.state, "file_max_upload_mb", 512)
    max_bytes = max_mb * 1024 * 1024
    abs_path.parent.mkdir(parents=True, exist_ok=True)
    default_dir_mode = _to_int_mode(getattr(request.app.state, "public_dir_mode", None), PUBLIC_DIR_MODE)
    default_file_mode = getattr(request.app.state, "public_file_mode", None)
    _ensure_public_mode(abs_path.parent, default_dir_mode)
    temp_path = abs_path.parent / f".{abs_path.name}.upload-{uuid4().hex}.tmp"
    written_bytes = 0
    try:
        with temp_path.open("wb") as handle:
            async for chunk in request.stream():
                if not chunk:
                    continue
                written_bytes += len(chunk)
                if written_bytes > max_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail="File too large",
                    )
                handle.write(chunk)
        temp_path.replace(abs_path)
    except Exception:
        if temp_path.exists():
            temp_path.unlink(missing_ok=True)
        raise
    _ensure_public_mode(abs_path, _to_int_mode(default_file_mode, PUBLIC_FILE_MODE))
    return {"path": path, "status": "ok"}


@router.post("/files/{path:path}")
async def post_dir(request: Request, path: str):
    """Create directory."""
    roots = get_root_paths(request)
    abs_path = resolve_allowed_path(roots, path)
    if abs_path is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path not allowed")
    abs_path.mkdir(parents=True, exist_ok=True)
    default_dir_mode = _to_int_mode(getattr(request.app.state, "public_dir_mode", None), PUBLIC_DIR_MODE)
    _ensure_public_mode(abs_path, default_dir_mode)
    return {"path": path, "status": "ok"}


@router.patch("/files/{path:path}")
async def rename_path(request: Request, path: str, body: RenameRequest):
    """Rename or move a file/directory."""
    roots = get_root_paths(request)
    abs_path = resolve_allowed_path(roots, path)
    if abs_path is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path not allowed")
    if not abs_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    new_abs = resolve_allowed_path(roots, body.new_path)
    if new_abs is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Destination not allowed")
    new_abs.parent.mkdir(parents=True, exist_ok=True)
    default_dir_mode = _to_int_mode(getattr(request.app.state, "public_dir_mode", None), PUBLIC_DIR_MODE)
    _ensure_public_mode(new_abs.parent, default_dir_mode)
    shutil.move(str(abs_path), str(new_abs))
    _ensure_public_mode(new_abs, _to_int_mode(getattr(request.app.state, "public_file_mode", None), PUBLIC_FILE_MODE))
    return {"old_path": path, "new_path": body.new_path, "status": "moved"}


@router.delete("/files/{path:path}")
async def delete_path(request: Request, path: str):
    """Delete file or directory."""
    roots = get_root_paths(request)
    abs_path = resolve_allowed_path(roots, path)
    if abs_path is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Path not allowed")
    if not abs_path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")
    if abs_path.is_dir():
        import shutil
        shutil.rmtree(abs_path)
    else:
        abs_path.unlink()
    return {"path": path, "status": "deleted"}
