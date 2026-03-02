"""Resolve path within allowed root_paths; reject traversal."""
from pathlib import Path


def resolve_allowed_path(root_paths: list[str], path: str) -> Path | None:
    """Return absolute Path if path is under one of root_paths; else None (forbidden)."""
    path = (path or "").strip("/").replace("\\", "/")
    # 空路径表示「列出第一个根目录」的内容，用于展开根节点
    if not path or path == ".":
        if not root_paths:
            return None
        first = Path(root_paths[0]).expanduser().resolve()
        if first.exists() and first.is_dir():
            return first
        return None
    if ".." in path or path.startswith("/"):
        return None
    # 若 path 以根目录名开头（如 "workspace" 或 "workspace/foo.txt"），去掉该前缀后解析，
    # 避免 /workspace/workspace 或 /workspace/workspace/foo.txt 的双层嵌套 404
    for root in root_paths:
        root_abs = Path(root).expanduser().resolve()
        root_name = root_abs.name
        if path == root_name:
            return root_abs if root_abs.exists() and root_abs.is_dir() else None
        if path.startswith(f"{root_name}/"):
            remaining = path[len(root_name) + 1:]
            if remaining and ".." not in remaining:
                candidate = (root_abs / remaining).resolve()
                try:
                    candidate.relative_to(root_abs)
                    return candidate
                except ValueError:
                    continue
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
