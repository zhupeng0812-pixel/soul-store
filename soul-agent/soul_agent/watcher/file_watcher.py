"""Watch paths and invoke callback on change (using watchfiles)."""
from pathlib import Path
from typing import Callable

def watch_paths(paths: list[Path], callback: Callable[[], None], *, timeout: float = 1.0) -> None:
    """Block and run callback when any path changes. Uses watchfiles."""
    try:
        from watchfiles import watch
    except ImportError:
        raise ImportError("watchfiles is required for sync --watch; pip install watchfiles")
    for _ in watch(*[str(p) for p in paths], debounce=500):
        callback()
