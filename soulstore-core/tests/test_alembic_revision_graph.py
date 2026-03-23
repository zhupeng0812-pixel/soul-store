from __future__ import annotations

import importlib.util
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[2]
VERSIONS_DIR = PROJECT_ROOT / "soulstore-core/alembic/versions"


def _load_migration_module(path: Path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    assert spec is not None and spec.loader is not None, f"Unable to load {path.name}"
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_down_revisions_point_to_existing_revision_ids():
    revisions: dict[str, Path] = {}
    down_revisions: list[tuple[Path, tuple[str, ...]]] = []

    for path in sorted(VERSIONS_DIR.glob("*.py")):
        if path.name == "__init__.py":
            continue
        module = _load_migration_module(path)
        revision = getattr(module, "revision", None)
        assert isinstance(revision, str) and revision, f"{path.name} must declare a revision id"
        revisions[revision] = path

        down_revision = getattr(module, "down_revision", None)
        if down_revision is None:
            continue
        if isinstance(down_revision, str):
            normalized = (down_revision,)
        else:
            normalized = tuple(down_revision)
        down_revisions.append((path, normalized))

    missing_links = [
        f"{path.name} -> {down_revision}"
        for path, normalized in down_revisions
        for down_revision in normalized
        if down_revision not in revisions
    ]
    assert not missing_links, "Missing Alembic down_revision targets:\n" + "\n".join(missing_links)
