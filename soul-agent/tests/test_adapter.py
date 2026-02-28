"""Tests for OpenClaw adapter."""
import tempfile
from pathlib import Path

import pytest

from soul_agent.adapter.openclaw import OpenClawAdapter
from soul_agent.adapter.base import SoulDiff


@pytest.fixture
def adapter():
    return OpenClawAdapter()


@pytest.fixture
def tmp_dir(tmp_path):
    return tmp_path


def test_detect_empty_dir(adapter, tmp_dir):
    assert adapter.detect(tmp_dir) is False


def test_detect_has_soul_md(adapter, tmp_dir):
    (tmp_dir / "SOUL.md").write_text("# Soul")
    assert adapter.detect(tmp_dir) is True


def test_export_and_import_soul(adapter, tmp_dir):
    soul = {
        "id": "test-id",
        "name": "test",
        "version": 1,
        "soul": "# SOUL",
        "identity": "# IDENTITY",
        "user": "",
        "agents": "",
        "bootstrap": "",
        "tools": "",
        "heartbeat": "",
        "memory": "",
    }
    adapter.export_soul(soul, tmp_dir)
    assert (tmp_dir / "SOUL.md").read_text() == "# SOUL"
    assert (tmp_dir / "IDENTITY.md").read_text() == "# IDENTITY"
    imported = adapter.import_soul(tmp_dir)
    assert imported["soul"] == "# SOUL"
    assert imported["identity"] == "# IDENTITY"


def test_diff_no_changes(adapter, tmp_dir):
    soul = {"name": "x", "soul": "a", "identity": "b", "user": "", "agents": "", "bootstrap": "", "tools": "", "heartbeat": "", "memory": ""}
    adapter.export_soul(soul, tmp_dir)
    diff = adapter.diff(soul, tmp_dir)
    assert diff.has_changes() is False


def test_diff_has_changes(adapter, tmp_dir):
    soul = {"name": "x", "soul": "a", "identity": "b", "user": "", "agents": "", "bootstrap": "", "tools": "", "heartbeat": "", "memory": ""}
    adapter.export_soul(soul, tmp_dir)
    (tmp_dir / "SOUL.md").write_text("changed")
    diff = adapter.diff(soul, tmp_dir)
    assert diff.has_changes() is True
    assert diff.soul == "changed"
