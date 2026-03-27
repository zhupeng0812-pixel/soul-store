"""FastAPI app and uvicorn run for file service."""
import os
from pathlib import Path
from typing import List

from fastapi import FastAPI

from soul_agent.fileserver.routes import router


PUBLIC_DIR_MODE = 0o777
PUBLIC_FILE_MODE = 0o666


def _ensure_shared_dir_mode(path: Path) -> Path:
    """Ensure workspace directories are writable by non-owner users too."""
    path = path.expanduser().resolve()
    path.mkdir(parents=True, exist_ok=True)
    try:
        st = path.stat()
        if path.is_dir():
            current_mode = st.st_mode & 0o777
            target_mode = current_mode | PUBLIC_DIR_MODE
            if current_mode != target_mode:
                path.chmod((st.st_mode & ~0o777) | target_mode)
    except OSError:
        # Do not fail service startup due to filesystem permission issues.
        # Endpoints will surface concrete errors if path remains unusable.
        pass
    return path


def create_app(
    root_paths: List[str] | None = None,
    max_upload_mb: int = 512,
) -> FastAPI:
    app = FastAPI(title="Soul-Agent File API")
    app.include_router(router)
    app.state.file_root_paths = [_ensure_shared_dir_mode(Path(p)) for p in (root_paths or ["~/.openclaw"])]
    app.state.file_max_upload_mb = max_upload_mb
    app.state.public_dir_mode = os.getenv("SOUL_AGENT_PUBLIC_DIR_MODE", f"{PUBLIC_DIR_MODE:o}")
    app.state.public_file_mode = os.getenv("SOUL_AGENT_PUBLIC_FILE_MODE", f"{PUBLIC_FILE_MODE:o}")
    return app


def run_server(host: str = "0.0.0.0", port: int = 8081, root_paths: List[str] | None = None, max_upload_mb: int = 512) -> None:
    import uvicorn
    app = create_app(root_paths=root_paths, max_upload_mb=max_upload_mb)
    uvicorn.run(app, host=host, port=port)
