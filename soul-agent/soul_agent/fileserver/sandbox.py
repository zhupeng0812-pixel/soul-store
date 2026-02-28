"""Resolve path within allowed root_paths; reject traversal."""
from pathlib import Path


def resolve_allowed_path(root_paths: list[str], path: str) -> Path | None:
    """Return absolute Path if path is under one of root_paths; else None (forbidden)."""
    if not path or path == ".":
        return None
    path = path.strip("/").replace("\\", "/")
    if ".." in path or path.startswith("/"):
        return None
    for root in root_paths:
        root_abs = Path(root).expanduser().resolve()
        candidate = (root_abs / path).resolve()
        try:
            candidate.relative_to(root_abs)
        except ValueError:
            continue
        return candidate
    return None


def list_roots(root_paths: list[str]) -> list[dict]:
    """Return list of {path, name} for each root (for GET /files)."""
    out = []
    for r in root_paths:
        p = Path(r).expanduser().resolve()
        if p.exists() and p.is_dir():
            out.append({"path": str(p), "name": p.name})
    return out


def list_dir(abs_path: Path) -> list[dict]:
    """List directory contents: {name, type: 'file'|'dir', size?}."""
    if not abs_path.is_dir():
        return []
    out = []
    for c in sorted(abs_path.iterdir()):
        st = c.stat()
        out.append({
            "name": c.name,
            "type": "dir" if c.is_dir() else "file",
            "size": st.st_size if c.is_file() else None,
        })
    return out
