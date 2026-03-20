import uuid

from soul_agent.adapter.openclaw import OpenClawAdapter
from soul_agent.cache.local_cache import LocalCache
from soul_agent.sync.sync_engine import pull_soul


def _remote_soul(*, soul_id: uuid.UUID, version: int, identity: str, memory: str, soul: str = "# SOUL") -> dict:
    return {
        "id": str(soul_id),
        "name": "max",
        "version": version,
        "soul": soul,
        "identity": identity,
        "user": "",
        "agents": "",
        "bootstrap": "",
        "tools": "",
        "heartbeat": "",
        "memory": memory,
    }


def _seed_cache(cache: LocalCache, soul_id: uuid.UUID, *, version: int, identity: str, memory: str, soul: str = "# SOUL") -> None:
    cache.set_soul(
        soul_id,
        version,
        "max",
        soul=soul,
        identity=identity,
        user="",
        agents="",
        bootstrap="",
        tools="",
        heartbeat="",
        memory=memory,
    )


class _FakeClient:
    def __init__(self, soul: dict):
        self.soul = soul

    def sync_status(self, soul_id, local_version=0):
        return {"version": self.soul["version"], "has_update": self.soul["version"] > local_version}

    def sync_pull(self, soul_id, from_version=0):
        return dict(self.soul)

    def get_soul(self, soul_id):
        return dict(self.soul)


def test_pull_soul_preserves_existing_local_files_without_cache(tmp_path):
    soul_id = uuid.uuid4()
    workspace = tmp_path / "workspace"
    workspace.mkdir()
    (workspace / "IDENTITY.md").write_text("# LOCAL IDENTITY", encoding="utf-8")
    cache = LocalCache(tmp_path / "cache.db")
    client = _FakeClient(
        _remote_soul(
            soul_id=soul_id,
            version=7,
            identity="# REMOTE IDENTITY",
            memory="# REMOTE MEMORY",
        )
    )

    pull_soul(client, cache, soul_id, "openclaw", workspace)

    assert (workspace / "IDENTITY.md").read_text(encoding="utf-8") == "# LOCAL IDENTITY"
    assert (workspace / "MEMORY.md").read_text(encoding="utf-8") == "# REMOTE MEMORY"
    cached = cache.get_soul(soul_id)
    assert cached is not None
    assert cached["identity"] == "# REMOTE IDENTITY"
    assert cached["version"] == 7


def test_pull_soul_preserves_local_customization_when_remote_version_is_unchanged(tmp_path):
    soul_id = uuid.uuid4()
    workspace = tmp_path / "workspace"
    cache = LocalCache(tmp_path / "cache.db")
    adapter = OpenClawAdapter()
    remote = _remote_soul(
        soul_id=soul_id,
        version=3,
        identity="# REMOTE IDENTITY",
        memory="# REMOTE MEMORY",
    )
    _seed_cache(cache, soul_id, version=3, identity=remote["identity"], memory=remote["memory"])
    adapter.export_soul(remote, workspace)
    (workspace / "IDENTITY.md").write_text("# LOCAL CUSTOM IDENTITY", encoding="utf-8")
    client = _FakeClient(remote)

    pull_soul(client, cache, soul_id, "openclaw", workspace)

    assert (workspace / "IDENTITY.md").read_text(encoding="utf-8") == "# LOCAL CUSTOM IDENTITY"
    assert (workspace / "MEMORY.md").read_text(encoding="utf-8") == "# REMOTE MEMORY"


def test_pull_soul_merges_remote_updates_without_clobbering_local_customization(tmp_path):
    soul_id = uuid.uuid4()
    workspace = tmp_path / "workspace"
    cache = LocalCache(tmp_path / "cache.db")
    adapter = OpenClawAdapter()
    old_remote = _remote_soul(
        soul_id=soul_id,
        version=4,
        identity="# REMOTE IDENTITY V1",
        memory="# REMOTE MEMORY V1",
    )
    new_remote = _remote_soul(
        soul_id=soul_id,
        version=5,
        identity="# REMOTE IDENTITY V1",
        memory="# REMOTE MEMORY V2",
    )
    _seed_cache(cache, soul_id, version=4, identity=old_remote["identity"], memory=old_remote["memory"])
    adapter.export_soul(old_remote, workspace)
    (workspace / "IDENTITY.md").write_text("# LOCAL CUSTOM IDENTITY", encoding="utf-8")
    client = _FakeClient(new_remote)

    pull_soul(client, cache, soul_id, "openclaw", workspace)

    assert (workspace / "IDENTITY.md").read_text(encoding="utf-8") == "# LOCAL CUSTOM IDENTITY"
    assert (workspace / "MEMORY.md").read_text(encoding="utf-8") == "# REMOTE MEMORY V2"
    cached = cache.get_soul(soul_id)
    assert cached is not None
    assert cached["memory"] == "# REMOTE MEMORY V2"


def test_pull_soul_applies_remote_change_when_local_file_still_matches_cache(tmp_path):
    soul_id = uuid.uuid4()
    workspace = tmp_path / "workspace"
    cache = LocalCache(tmp_path / "cache.db")
    adapter = OpenClawAdapter()
    old_remote = _remote_soul(
        soul_id=soul_id,
        version=8,
        identity="# REMOTE IDENTITY V1",
        memory="# REMOTE MEMORY",
    )
    new_remote = _remote_soul(
        soul_id=soul_id,
        version=9,
        identity="# REMOTE IDENTITY V2",
        memory="# REMOTE MEMORY",
    )
    _seed_cache(cache, soul_id, version=8, identity=old_remote["identity"], memory=old_remote["memory"])
    adapter.export_soul(old_remote, workspace)
    client = _FakeClient(new_remote)

    pull_soul(client, cache, soul_id, "openclaw", workspace)

    assert (workspace / "IDENTITY.md").read_text(encoding="utf-8") == "# REMOTE IDENTITY V2"
