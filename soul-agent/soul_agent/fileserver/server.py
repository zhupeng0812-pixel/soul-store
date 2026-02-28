"""FastAPI app and uvicorn run for file service."""
from pathlib import Path
from typing import List

from fastapi import FastAPI

from soul_agent.fileserver.routes import router


def create_app(
    root_paths: List[str] | None = None,
    max_upload_mb: int = 50,
) -> FastAPI:
    app = FastAPI(title="Soul-Agent File API")
    app.include_router(router)
    app.state.file_root_paths = [Path(p).expanduser().resolve() for p in (root_paths or ["~/.openclaw"])]
    app.state.file_max_upload_mb = max_upload_mb
    return app


def run_server(host: str = "0.0.0.0", port: int = 8081, root_paths: List[str] | None = None, max_upload_mb: int = 50) -> None:
    import uvicorn
    app = create_app(root_paths=root_paths, max_upload_mb=max_upload_mb)
    uvicorn.run(app, host=host, port=port)
