import uuid
from types import SimpleNamespace

from typer.testing import CliRunner

from soul_agent.cache.local_cache import LocalCache
from soul_agent.cli import app


runner = CliRunner()


class _FakeClient:
    def __init__(self, instance: dict):
        self.instance = dict(instance)
        self.register_calls: list[tuple[uuid.UUID, dict]] = []

    def get_openclaw_instance(self, instance_id: uuid.UUID) -> dict:
        assert str(instance_id) == self.instance["id"]
        return dict(self.instance)

    def register_local_openclaw_instance(self, instance_id: uuid.UUID, payload: dict) -> dict:
        self.register_calls.append((instance_id, dict(payload)))
        merged = dict(self.instance)
        merged.update(payload)
        return merged


def _fake_config(home):
    return SimpleNamespace(
        home=home,
        default_path="~/.openclaw/workspace",
        file_service=SimpleNamespace(root_paths=["~/workspace"], max_upload_mb=100),
    )


def test_attach_registers_local_instance_and_caches_shell_id(tmp_path, monkeypatch):
    instance_id = uuid.uuid4()
    soul_id = uuid.uuid4()
    cache = LocalCache(tmp_path / "cache.db")
    client = _FakeClient(
        {
            "id": str(instance_id),
            "name": "seed-local-instance",
            "shell_type": "openclaw",
            "source": "local_manual",
            "soul_id": str(soul_id),
        }
    )

    monkeypatch.setattr("soul_agent.cli._config", lambda: _fake_config(tmp_path))
    monkeypatch.setattr("soul_agent.cli._store", lambda cfg=None: object())
    monkeypatch.setattr("soul_agent.cli._client", lambda store=None: client)
    monkeypatch.setattr("soul_agent.cli._cache", lambda cfg=None: cache)

    result = runner.invoke(
        app,
        [
            "attach",
            "--instance-id",
            str(instance_id),
            "--name",
            "damon-mac",
        ],
    )

    assert result.exit_code == 0, result.output
    assert cache.get_shell_id() == instance_id
    assert len(client.register_calls) == 1
    _, payload = client.register_calls[0]
    assert payload["name"] == "damon-mac"
    assert payload["capabilities"]["file_service"]["enabled"] is False
    assert payload["capabilities"]["soul_sync"]["mode"] == "sync-only"
    assert str(soul_id) in result.output


def test_sync_daemon_uses_instance_id_for_heartbeat(tmp_path, monkeypatch):
    instance_id = uuid.uuid4()
    soul_id = uuid.uuid4()
    cache = LocalCache(tmp_path / "cache.db")
    cache.set_shell_id(instance_id)
    created_threads: list[dict] = []

    class _DummyThread:
        def __init__(self, target=None, args=(), kwargs=None, daemon=None):
            created_threads.append(
                {
                    "target": target,
                    "args": args,
                    "kwargs": kwargs or {},
                    "daemon": daemon,
                }
            )

        def start(self):
            return None

    monkeypatch.setattr("soul_agent.cli._config", lambda: _fake_config(tmp_path))
    monkeypatch.setattr("soul_agent.cli._store", lambda cfg=None: object())
    monkeypatch.setattr("soul_agent.cli._client", lambda store=None: object())
    monkeypatch.setattr("soul_agent.cli._cache", lambda cfg=None: cache)
    monkeypatch.setattr(
        "soul_agent.cli.pull_soul",
        lambda *args, **kwargs: {"name": "Local Soul", "version": 1},
    )
    monkeypatch.setattr("soul_agent.cli.threading.Thread", _DummyThread)
    monkeypatch.setattr(
        "soul_agent.watcher.file_watcher.watch_paths",
        lambda *args, **kwargs: (_ for _ in ()).throw(KeyboardInterrupt()),
    )

    result = runner.invoke(
        app,
        [
            "sync",
            "--soul-id",
            str(soul_id),
            "--path",
            str(tmp_path / "workspace"),
            "--daemon",
            "--instance-id",
            str(instance_id),
        ],
    )

    assert result.exit_code == 0, result.output
    assert created_threads
    poll_thread = created_threads[0]
    assert poll_thread["kwargs"]["send_heartbeat"] is True
    assert poll_thread["kwargs"]["instance_id"] == instance_id
