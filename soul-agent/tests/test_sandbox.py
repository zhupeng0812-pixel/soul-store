"""Tests for fileserver sandbox path resolution."""
import tempfile
from pathlib import Path

import pytest

from soul_agent.fileserver.sandbox import resolve_allowed_path, list_roots, list_dir


@pytest.fixture
def workspace(tmp_path):
    """Create a temporary workspace directory with some files."""
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "SOUL.md").write_text("# Soul")
    (ws / "subdir").mkdir()
    (ws / "subdir" / "file.txt").write_text("hello")
    return ws


def roots(workspace: Path) -> list[str]:
    return [str(workspace)]


class TestResolveAllowedPath:
    def test_empty_path_returns_root(self, workspace):
        result = resolve_allowed_path(roots(workspace), "")
        assert result == workspace

    def test_dot_path_returns_root(self, workspace):
        result = resolve_allowed_path(roots(workspace), ".")
        assert result == workspace

    def test_root_name_alone(self, workspace):
        """GET /files/workspace → should return /workspace itself."""
        result = resolve_allowed_path(roots(workspace), "workspace")
        assert result == workspace

    def test_root_prefixed_file(self, workspace):
        """GET /files/workspace/SOUL.md → should return /workspace/SOUL.md."""
        result = resolve_allowed_path(roots(workspace), "workspace/SOUL.md")
        assert result == workspace / "SOUL.md"

    def test_root_prefixed_subdir(self, workspace):
        """GET /files/workspace/subdir → should return /workspace/subdir."""
        result = resolve_allowed_path(roots(workspace), "workspace/subdir")
        assert result == workspace / "subdir"

    def test_root_prefixed_nested_file(self, workspace):
        """GET /files/workspace/subdir/file.txt → /workspace/subdir/file.txt."""
        result = resolve_allowed_path(roots(workspace), "workspace/subdir/file.txt")
        assert result == workspace / "subdir" / "file.txt"

    def test_direct_file_no_prefix(self, workspace):
        """GET /files/SOUL.md → /workspace/SOUL.md (no root prefix)."""
        result = resolve_allowed_path(roots(workspace), "SOUL.md")
        assert result == workspace / "SOUL.md"

    def test_traversal_rejected(self, workspace):
        assert resolve_allowed_path(roots(workspace), "../etc/passwd") is None

    def test_traversal_in_root_prefixed(self, workspace):
        assert resolve_allowed_path(roots(workspace), "workspace/../etc/passwd") is None

    def test_absolute_path_stripped_and_resolved_inside_root(self, workspace):
        # Leading slash is stripped first, so /etc/passwd → etc/passwd → /workspace/etc/passwd (inside root)
        result = resolve_allowed_path(roots(workspace), "/etc/passwd")
        assert result == workspace / "etc" / "passwd"  # resolved path, file may not exist

    def test_no_roots_returns_none(self):
        assert resolve_allowed_path([], "") is None
        assert resolve_allowed_path([], "SOUL.md") is None


class TestListRoots:
    def test_returns_existing_root(self, workspace):
        result = list_roots([str(workspace)])
        assert len(result) == 1
        assert result[0]["name"] == "workspace"
        assert result[0]["path"] == str(workspace)

    def test_skips_nonexistent(self, tmp_path):
        result = list_roots([str(tmp_path / "nonexistent")])
        assert result == []


class TestListDir:
    def test_lists_files_and_dirs(self, workspace):
        items = list_dir(workspace)
        names = {i["name"] for i in items}
        assert "SOUL.md" in names
        assert "subdir" in names

    def test_types_correct(self, workspace):
        items = {i["name"]: i for i in list_dir(workspace)}
        assert items["SOUL.md"]["type"] == "file"
        assert items["subdir"]["type"] == "dir"

    def test_file_has_size(self, workspace):
        items = {i["name"]: i for i in list_dir(workspace)}
        assert items["SOUL.md"]["size"] is not None
        assert items["subdir"]["size"] is None

    def test_nondir_returns_empty(self, workspace):
        assert list_dir(workspace / "SOUL.md") == []
