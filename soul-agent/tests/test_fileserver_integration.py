"""Integration tests for fileserver HTTP routes, especially path resolution fixes."""
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from soul_agent.fileserver.server import create_app


@pytest.fixture
def workspace(tmp_path):
    """Create a temporary workspace with sample files."""
    ws = tmp_path / "workspace"
    ws.mkdir()
    (ws / "SOUL.md").write_text("# Soul content")
    (ws / "IDENTITY.md").write_text("# Identity content")
    sub = ws / "projects"
    sub.mkdir()
    (sub / "plan.txt").write_text("project plan")
    return ws


@pytest.fixture
def client(workspace):
    app = create_app(root_paths=[str(workspace)])
    return TestClient(app)


class TestListEndpoints:
    def test_get_roots(self, client):
        """GET /files → list roots."""
        r = client.get("/files")
        assert r.status_code == 200
        data = r.json()
        assert "paths" in data
        assert any(p["name"] == "workspace" for p in data["paths"])

    def test_list_root_content_trailing_slash(self, client):
        """GET /files/ → list workspace contents."""
        r = client.get("/files/")
        assert r.status_code == 200
        data = r.json()
        assert "entries" in data
        names = {e["name"] for e in data["entries"]}
        assert "SOUL.md" in names
        assert "projects" in names

    def test_list_workspace_by_name(self, client):
        """GET /files/workspace → list workspace contents (root name prefix fix)."""
        r = client.get("/files/workspace")
        assert r.status_code == 200
        data = r.json()
        assert "entries" in data
        names = {e["name"] for e in data["entries"]}
        assert "SOUL.md" in names

    def test_list_subdir_with_root_prefix(self, client):
        """GET /files/workspace/projects → list subdir (root-prefixed path fix)."""
        r = client.get("/files/workspace/projects")
        assert r.status_code == 200
        data = r.json()
        assert "entries" in data
        names = {e["name"] for e in data["entries"]}
        assert "plan.txt" in names

    def test_list_subdir_without_root_prefix(self, client):
        """GET /files/projects → list subdir (direct relative path)."""
        r = client.get("/files/projects")
        assert r.status_code == 200
        data = r.json()
        names = {e["name"] for e in data["entries"]}
        assert "plan.txt" in names


class TestFileEndpoints:
    def test_read_file_direct(self, client):
        """GET /files/SOUL.md → file content."""
        r = client.get("/files/SOUL.md")
        assert r.status_code == 200
        assert "Soul content" in r.text

    def test_read_file_with_root_prefix(self, client):
        """GET /files/workspace/SOUL.md → file content (root-prefixed path fix)."""
        r = client.get("/files/workspace/SOUL.md")
        assert r.status_code == 200
        assert "Soul content" in r.text

    def test_read_file_nested_with_root_prefix(self, client):
        """GET /files/workspace/projects/plan.txt → nested file with prefix."""
        r = client.get("/files/workspace/projects/plan.txt")
        assert r.status_code == 200
        assert "project plan" in r.text

    def test_nonexistent_file_404(self, client):
        """GET /files/nonexistent.txt → 404."""
        r = client.get("/files/nonexistent.txt")
        assert r.status_code == 404

    def test_traversal_rejected(self, client):
        """GET /files/../etc/passwd → 403."""
        r = client.get("/files/../etc/passwd")
        assert r.status_code in (403, 404)

    def test_put_and_read_file_with_root_prefix(self, client):
        """PUT /files/workspace/new.txt + GET /files/workspace/new.txt."""
        r = client.put("/files/workspace/new.txt", content=b"hello world", headers={"Content-Type": "text/plain"})
        assert r.status_code == 200
        r2 = client.get("/files/workspace/new.txt")
        assert r2.status_code == 200
        assert "hello world" in r2.text
