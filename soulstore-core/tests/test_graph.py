"""Tests for graph visualization API endpoints.

运行: cd soulstore-core && uv run pytest tests/test_graph.py -v
前提: PostgreSQL 已启动, alembic upgrade head 已执行, python -m seeds.seed 已执行
"""

import pytest
from httpx import AsyncClient


class TestGraphTopology:
    """核心业务关系图 API"""

    async def test_topology_returns_nodes_and_edges(self, client_with_auth: AsyncClient):
        r = await client_with_auth.get("/api/v1/graph/topology")
        assert r.status_code == 200
        data = r.json()
        assert "nodes" in data
        assert "edges" in data
        assert isinstance(data["nodes"], list)
        assert isinstance(data["edges"], list)

    async def test_topology_node_structure(self, client_with_auth: AsyncClient):
        r = await client_with_auth.get("/api/v1/graph/topology")
        assert r.status_code == 200
        data = r.json()
        for node in data["nodes"]:
            assert "id" in node
            assert "type" in node
            assert "label" in node
            assert "data" in node
            assert node["type"] in ("user", "soul", "shell", "openclaw", "ecs")

    async def test_topology_edge_structure(self, client_with_auth: AsyncClient):
        r = await client_with_auth.get("/api/v1/graph/topology")
        assert r.status_code == 200
        data = r.json()
        for edge in data["edges"]:
            assert "id" in edge
            assert "source" in edge
            assert "target" in edge
            assert "type" in edge

    async def test_topology_focus_invalid_id(self, client_with_auth: AsyncClient):
        """Focus on non-existent soul returns empty graph."""
        r = await client_with_auth.get(
            "/api/v1/graph/topology",
            params={"center_type": "soul", "center_id": "00000000-0000-0000-0000-000000000000"},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["nodes"] == []
        assert data["edges"] == []


class TestOrgTree:
    """组织架构图 API"""

    async def test_org_tree_returns_nodes_and_edges(self, client_with_auth: AsyncClient):
        r = await client_with_auth.get("/api/v1/graph/org-tree")
        assert r.status_code == 200
        data = r.json()
        assert "nodes" in data
        assert "edges" in data

    async def test_org_tree_without_users(self, client_with_auth: AsyncClient):
        r = await client_with_auth.get("/api/v1/graph/org-tree", params={"include_users": False})
        assert r.status_code == 200
        data = r.json()
        for node in data["nodes"]:
            assert node["type"] in ("organization", "department")

    async def test_org_tree_node_types(self, client_with_auth: AsyncClient):
        r = await client_with_auth.get("/api/v1/graph/org-tree")
        assert r.status_code == 200
        data = r.json()
        types = {n["type"] for n in data["nodes"]}
        # Should have at least org node (if user has org)
        # May be empty if no org assigned
        for t in types:
            assert t in ("organization", "department", "user")

    async def test_unauthenticated_returns_401(self, client: AsyncClient):
        r = await client.get("/api/v1/graph/topology")
        assert r.status_code == 401
        r2 = await client.get("/api/v1/graph/org-tree")
        assert r2.status_code == 401
