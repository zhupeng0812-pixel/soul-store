import json
import uuid
from types import SimpleNamespace

import pytest

from app.services import deploy_service
from app.services import openclaw_config_service as config_svc
from app.utils.crypto import encrypt_credential


class _FakeDB:
    async def flush(self):
        return None

    async def commit(self):
        return None


class _FakeTransactionalDB:
    def __init__(self):
        self.transaction_open = False
        self.invalid_transaction = False
        self.commit_calls = 0

    async def flush(self):
        if self.invalid_transaction:
            raise RuntimeError("idle transaction timed out")
        self.transaction_open = True

    async def commit(self):
        self.transaction_open = False
        self.commit_calls += 1


@pytest.mark.asyncio
async def test_deploy_instance_force_recreates_services(monkeypatch: pytest.MonkeyPatch):
    instance_id = uuid.uuid4()
    ecs_id = uuid.uuid4()
    instance = SimpleNamespace(
        id=instance_id,
        ecs_id=ecs_id,
        image=SimpleNamespace(image_ref="ghcr.io/openclaw/openclaw:latest"),
        soul_id=None,
        soul_agent_token=None,
        soul_agent_container_name=None,
        gateway_token=None,
        bridge_token="bridge-token",
        model_provider="anthropic",
        model_name="anthropic/claude-sonnet-4-20250514",
        llm_access_mode="gateway",
        endpoints={},
        deploy_status=None,
        docker_compose_hash=None,
        deployed_at=None,
        openclaw_config=None,
        health={},
    )
    commands: list[str] = []

    async def fake_create_deploy_log(*args, **kwargs):
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_finish_deploy_log(*args, **kwargs):
        return None

    async def fake_execute_command(db, target_ecs_id, command, timeout=30, **kwargs):
        assert target_ecs_id == ecs_id
        commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    async def fake_is_local_ecs(*args, **kwargs):
        return False

    async def fake_resolve_base_dir(*args, **kwargs):
        return "/opt/soulstore/instances"

    async def fake_resolve_plugin_dir(*args, **kwargs):
        return "/opt/soulstore/plugins/soul-bridge"

    async def fake_ensure_openclaw_image_on_ecs(*args, **kwargs):
        return None

    async def fake_inject_soul_to_workspace(*args, **kwargs):
        return None

    async def fake_ensure_soul_agent_image_on_ecs(*args, **kwargs):
        return None

    async def fake_get_instance_models(*args, **kwargs):
        return []

    async def fake_list_openclaw_instances(*args, **kwargs):
        return [instance]

    async def fake_resolve_effective_openclaw_config(*args, **kwargs):
        return "generated", {"ok": True}, None, {"ok": True}

    async def fake_write_instance_runtime_files_to_remote(*args, **kwargs):
        return "/opt/soulstore/instances/runtime/openclaw.json", None

    async def fake_sync_enabled_instance_skills_to_workspace(*args, **kwargs):
        return []

    monkeypatch.setattr(deploy_service, "_create_deploy_log", fake_create_deploy_log)
    monkeypatch.setattr(deploy_service, "_finish_deploy_log", fake_finish_deploy_log)
    monkeypatch.setattr(deploy_service, "_is_local_ecs", fake_is_local_ecs)
    monkeypatch.setattr(deploy_service, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(deploy_service, "_resolve_plugin_dir", fake_resolve_plugin_dir)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_openclaw_image_on_ecs",
        fake_ensure_openclaw_image_on_ecs,
    )
    monkeypatch.setattr(deploy_service, "_inject_soul_to_workspace", fake_inject_soul_to_workspace)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_soul_agent_image_on_ecs",
        fake_ensure_soul_agent_image_on_ecs,
    )
    monkeypatch.setattr(
        deploy_service.model_svc,
        "get_instance_models",
        fake_get_instance_models,
    )
    monkeypatch.setattr(
        deploy_service.oc_svc,
        "list_openclaw_instances",
        fake_list_openclaw_instances,
    )
    monkeypatch.setattr(
        deploy_service,
        "resolve_effective_openclaw_config",
        fake_resolve_effective_openclaw_config,
    )
    monkeypatch.setattr(
        deploy_service,
        "_write_instance_runtime_files_to_remote",
        fake_write_instance_runtime_files_to_remote,
    )
    monkeypatch.setattr(
        deploy_service,
        "sync_enabled_instance_skills_to_workspace",
        fake_sync_enabled_instance_skills_to_workspace,
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_openclaw_config",
        lambda *args, **kwargs: {"ok": True},
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_compose",
        lambda *args, **kwargs: "services:\n  openclaw-test:\n    image: ghcr.io/openclaw/openclaw:latest\n",
    )
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    ok = await deploy_service.deploy_instance(
        _FakeDB(),
        instance,
        "ws://127.0.0.1:8000/api/v1/bridge/ws",
    )

    assert ok is True
    start_cmd = next(
        command for command in commands if "docker compose -f" in command and " up -d " in command
    )
    assert "--force-recreate --remove-orphans" in start_cmd
    assert f"openclaw-{str(instance_id).split('-')[0]}" in start_cmd
    assert f"soul-agent-{str(instance_id).replace('-', '')[:12]}" in start_cmd


@pytest.mark.asyncio
async def test_deploy_instance_creates_sidecar_apikey_for_instance_owner(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    ecs_id = uuid.uuid4()
    soul_id = uuid.uuid4()
    ecs_owner_id = uuid.uuid4()
    soul_owner_id = uuid.uuid4()
    old_apikey_id = uuid.uuid4()
    old_apikey = SimpleNamespace(id=old_apikey_id, user_id=ecs_owner_id)
    created_apikey = SimpleNamespace(id=uuid.uuid4(), user_id=soul_owner_id)
    create_calls: list[uuid.UUID] = []
    deleted_ids: list[uuid.UUID] = []

    instance = SimpleNamespace(
        id=instance_id,
        ecs_id=ecs_id,
        owner_id=None,
        image=SimpleNamespace(image_ref="ghcr.io/openclaw/openclaw:latest"),
        soul_id=soul_id,
        soul_agent_token=encrypt_credential(json.dumps({"id": str(old_apikey_id), "key": "sk_old"})),
        soul_agent_container_name=None,
        gateway_token=None,
        bridge_token="bridge-token",
        model_provider="anthropic",
        model_name="anthropic/claude-sonnet-4-20250514",
        llm_access_mode="gateway",
        endpoints={},
        deploy_status=None,
        docker_compose_hash=None,
        deployed_at=None,
        openclaw_config=None,
        health={},
    )
    commands: list[str] = []

    class _FakeDBWithSoul(_FakeDB):
        async def get(self, model, key):
            if model.__name__ == "Soul" and key == soul_id:
                return SimpleNamespace(owner_id=soul_owner_id)
            return None

    async def fake_create_deploy_log(*args, **kwargs):
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_finish_deploy_log(*args, **kwargs):
        return None

    async def fake_execute_command(db, target_ecs_id, command, timeout=30, **kwargs):
        assert target_ecs_id == ecs_id
        commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    async def fake_is_local_ecs(*args, **kwargs):
        return False

    async def fake_resolve_base_dir(*args, **kwargs):
        return "/opt/soulstore/instances"

    async def fake_resolve_plugin_dir(*args, **kwargs):
        return "/opt/soulstore/plugins/soul-bridge"

    async def fake_ensure_openclaw_image_on_ecs(*args, **kwargs):
        return None

    async def fake_inject_soul_to_workspace(*args, **kwargs):
        return None

    async def fake_ensure_soul_agent_image_on_ecs(*args, **kwargs):
        return None

    async def fake_get_instance_models(*args, **kwargs):
        return []

    async def fake_list_openclaw_instances(*args, **kwargs):
        return [instance]

    async def fake_resolve_effective_openclaw_config(*args, **kwargs):
        return "generated", {"ok": True}, None, {"ok": True}

    async def fake_write_instance_runtime_files_to_remote(*args, **kwargs):
        return "/opt/soulstore/instances/runtime/openclaw.json", None

    async def fake_sync_enabled_instance_skills_to_workspace(*args, **kwargs):
        return []

    async def fake_get_ecs(*args, **kwargs):
        return SimpleNamespace(owner_id=ecs_owner_id)

    async def fake_create_apikey(db, user_id, data):
        create_calls.append(user_id)
        return created_apikey, "sk_new"

    async def fake_get_apikey(db, apikey_id, user_id=None):
        assert user_id is None
        return old_apikey if apikey_id == old_apikey_id else None

    async def fake_delete_apikey(db, apikey):
        deleted_ids.append(apikey.id)

    monkeypatch.setattr(deploy_service, "_create_deploy_log", fake_create_deploy_log)
    monkeypatch.setattr(deploy_service, "_finish_deploy_log", fake_finish_deploy_log)
    monkeypatch.setattr(deploy_service, "_is_local_ecs", fake_is_local_ecs)
    monkeypatch.setattr(deploy_service, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(deploy_service, "_resolve_plugin_dir", fake_resolve_plugin_dir)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_openclaw_image_on_ecs",
        fake_ensure_openclaw_image_on_ecs,
    )
    monkeypatch.setattr(deploy_service, "_inject_soul_to_workspace", fake_inject_soul_to_workspace)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_soul_agent_image_on_ecs",
        fake_ensure_soul_agent_image_on_ecs,
    )
    monkeypatch.setattr(
        deploy_service.model_svc,
        "get_instance_models",
        fake_get_instance_models,
    )
    monkeypatch.setattr(
        deploy_service.oc_svc,
        "list_openclaw_instances",
        fake_list_openclaw_instances,
    )
    monkeypatch.setattr(
        deploy_service.ecs_svc,
        "get_ecs",
        fake_get_ecs,
    )
    monkeypatch.setattr(
        deploy_service.apikey_service,
        "create_apikey",
        fake_create_apikey,
    )
    monkeypatch.setattr(
        deploy_service.apikey_service,
        "get_apikey",
        fake_get_apikey,
    )
    monkeypatch.setattr(
        deploy_service.apikey_service,
        "delete_apikey",
        fake_delete_apikey,
    )
    monkeypatch.setattr(
        deploy_service,
        "resolve_effective_openclaw_config",
        fake_resolve_effective_openclaw_config,
    )
    monkeypatch.setattr(
        deploy_service,
        "_write_instance_runtime_files_to_remote",
        fake_write_instance_runtime_files_to_remote,
    )
    monkeypatch.setattr(
        deploy_service,
        "sync_enabled_instance_skills_to_workspace",
        fake_sync_enabled_instance_skills_to_workspace,
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_openclaw_config",
        lambda *args, **kwargs: {"ok": True},
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_compose",
        lambda *args, **kwargs: "services:\n  openclaw-test:\n    image: ghcr.io/openclaw/openclaw:latest\n",
    )
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    ok = await deploy_service.deploy_instance(
        _FakeDBWithSoul(),
        instance,
        "ws://127.0.0.1:8000/api/v1/bridge/ws",
    )

    assert ok is True
    assert instance.owner_id == soul_owner_id
    assert create_calls == [soul_owner_id]
    assert deleted_ids == [old_apikey_id]
    assert instance.soul_agent_container_name == f"soul-agent-{str(instance_id).replace('-', '')[:12]}"
    assert "sk_new" in deploy_service._decode_soul_agent_token(instance.soul_agent_token)[1]
    start_cmd = next(
        command for command in commands if "docker compose -f" in command and " up -d " in command
    )
    assert f"soul-agent-{str(instance_id).replace('-', '')[:12]}" in start_cmd


@pytest.mark.asyncio
async def test_deploy_instance_overwrites_soul_files_once_after_rebind(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    ecs_id = uuid.uuid4()
    soul_id = uuid.uuid4()
    owner_id = uuid.uuid4()
    apikey = SimpleNamespace(id=uuid.uuid4(), user_id=owner_id)
    inject_overwrite_values: list[bool] = []

    instance = SimpleNamespace(
        id=instance_id,
        ecs_id=ecs_id,
        owner_id=owner_id,
        image=SimpleNamespace(image_ref="ghcr.io/openclaw/openclaw:latest"),
        soul_id=soul_id,
        soul_agent_token=None,
        soul_agent_container_name=None,
        gateway_token=None,
        bridge_token="bridge-token",
        model_provider="anthropic",
        model_name="anthropic/claude-sonnet-4-20250514",
        llm_access_mode="gateway",
        endpoints={},
        deploy_status=None,
        docker_compose_hash=None,
        deployed_at=None,
        openclaw_config=None,
        health={},
        provision={},
    )
    config_svc.mark_workspace_soul_rebind_pending(instance)

    class _FakeDBWithFlush(_FakeDB):
        def __init__(self):
            self.flush_calls = 0

        async def flush(self):
            self.flush_calls += 1

    async def fake_create_deploy_log(*args, **kwargs):
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_finish_deploy_log(*args, **kwargs):
        return None

    async def fake_execute_command(db, target_ecs_id, command, timeout=30, **kwargs):
        assert target_ecs_id == ecs_id
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    async def fake_is_local_ecs(*args, **kwargs):
        return False

    async def fake_resolve_base_dir(*args, **kwargs):
        return "/opt/soulstore/instances"

    async def fake_resolve_plugin_dir(*args, **kwargs):
        return "/opt/soulstore/plugins/soul-bridge"

    async def fake_ensure_openclaw_image_on_ecs(*args, **kwargs):
        return None

    async def fake_inject_soul_to_workspace(*args, **kwargs):
        inject_overwrite_values.append(bool(kwargs.get("overwrite_existing")))
        return True

    async def fake_ensure_soul_agent_image_on_ecs(*args, **kwargs):
        return None

    async def fake_get_instance_models(*args, **kwargs):
        return []

    async def fake_list_openclaw_instances(*args, **kwargs):
        return [instance]

    async def fake_resolve_effective_openclaw_config(*args, **kwargs):
        return "generated", {"ok": True}, None, {"ok": True}

    async def fake_write_instance_runtime_files_to_remote(*args, **kwargs):
        return "/opt/soulstore/instances/runtime/openclaw.json", None

    async def fake_sync_enabled_instance_skills_to_workspace(*args, **kwargs):
        return []

    async def fake_get_ecs(*args, **kwargs):
        return SimpleNamespace(owner_id=owner_id)

    async def fake_resolve_soul_agent_owner_id(*args, **kwargs):
        return owner_id

    async def fake_create_apikey(*args, **kwargs):
        return apikey, "sk_new"

    monkeypatch.setattr(deploy_service, "_create_deploy_log", fake_create_deploy_log)
    monkeypatch.setattr(deploy_service, "_finish_deploy_log", fake_finish_deploy_log)
    monkeypatch.setattr(deploy_service, "_is_local_ecs", fake_is_local_ecs)
    monkeypatch.setattr(deploy_service, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(deploy_service, "_resolve_plugin_dir", fake_resolve_plugin_dir)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_openclaw_image_on_ecs",
        fake_ensure_openclaw_image_on_ecs,
    )
    monkeypatch.setattr(
        deploy_service,
        "_inject_soul_to_workspace",
        fake_inject_soul_to_workspace,
    )
    monkeypatch.setattr(
        deploy_service,
        "_ensure_soul_agent_image_on_ecs",
        fake_ensure_soul_agent_image_on_ecs,
    )
    monkeypatch.setattr(
        deploy_service.model_svc,
        "get_instance_models",
        fake_get_instance_models,
    )
    monkeypatch.setattr(
        deploy_service.oc_svc,
        "list_openclaw_instances",
        fake_list_openclaw_instances,
    )
    monkeypatch.setattr(
        deploy_service.ecs_svc,
        "get_ecs",
        fake_get_ecs,
    )
    monkeypatch.setattr(
        deploy_service,
        "resolve_effective_openclaw_config",
        fake_resolve_effective_openclaw_config,
    )
    monkeypatch.setattr(
        deploy_service,
        "_write_instance_runtime_files_to_remote",
        fake_write_instance_runtime_files_to_remote,
    )
    monkeypatch.setattr(
        deploy_service,
        "sync_enabled_instance_skills_to_workspace",
        fake_sync_enabled_instance_skills_to_workspace,
    )
    monkeypatch.setattr(
        deploy_service,
        "_resolve_soul_agent_owner_id",
        fake_resolve_soul_agent_owner_id,
    )
    monkeypatch.setattr(
        deploy_service.apikey_service,
        "create_apikey",
        fake_create_apikey,
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_openclaw_config",
        lambda *args, **kwargs: {"ok": True},
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_compose",
        lambda *args, **kwargs: "services:\n  openclaw-test:\n    image: ghcr.io/openclaw/openclaw:latest\n",
    )
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    fake_db = _FakeDBWithFlush()
    ok = await deploy_service.deploy_instance(
        fake_db,
        instance,
        "ws://127.0.0.1:8000/api/v1/bridge/ws",
    )

    assert ok is True
    assert inject_overwrite_values == [True]
    assert config_svc.should_force_workspace_soul_overwrite(instance) is False
    assert fake_db.flush_calls >= 2


@pytest.mark.asyncio
async def test_deploy_instance_installs_dingtalk_connector_when_channel_enabled(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    ecs_id = uuid.uuid4()
    instance = SimpleNamespace(
        id=instance_id,
        ecs_id=ecs_id,
        image=SimpleNamespace(image_ref="ghcr.io/openclaw/openclaw:latest"),
        soul_id=None,
        soul_agent_token=None,
        soul_agent_container_name=None,
        gateway_token=None,
        bridge_token="bridge-token",
        model_provider="anthropic",
        model_name="anthropic/claude-sonnet-4-20250514",
        llm_access_mode="gateway",
        endpoints={},
        deploy_status=None,
        docker_compose_hash=None,
        deployed_at=None,
        openclaw_config=None,
        health={},
    )
    commands: list[str] = []
    plugin_probe_count = 0

    async def fake_create_deploy_log(*args, **kwargs):
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_finish_deploy_log(*args, **kwargs):
        return None

    async def fake_execute_command(db, target_ecs_id, command, timeout=30, **kwargs):
        nonlocal plugin_probe_count
        assert target_ecs_id == ecs_id
        commands.append(command)
        if "test -f" in command:
            plugin_probe_count += 1
            exit_code = 1 if plugin_probe_count == 1 else 0
            return SimpleNamespace(exit_code=exit_code, stdout="", stderr="")
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    async def fake_is_local_ecs(*args, **kwargs):
        return False

    async def fake_resolve_base_dir(*args, **kwargs):
        return "/opt/soulstore/instances"

    async def fake_resolve_plugin_dir(*args, **kwargs):
        return "/opt/soulstore/plugins/soul-bridge"

    async def fake_ensure_openclaw_image_on_ecs(*args, **kwargs):
        return None

    async def fake_inject_soul_to_workspace(*args, **kwargs):
        return None

    async def fake_ensure_soul_agent_image_on_ecs(*args, **kwargs):
        return None

    async def fake_get_instance_models(*args, **kwargs):
        return []

    async def fake_list_openclaw_instances(*args, **kwargs):
        return [instance]

    async def fake_resolve_effective_openclaw_config(*args, **kwargs):
        config = {
            "channels": {
                "dingtalk-connector": {
                    "enabled": True,
                    "clientId": "ding-client",
                    "clientSecret": "ding-secret",
                    "gatewayToken": "gateway-token",
                }
            }
        }
        return "generated", config, None, config

    async def fake_write_instance_runtime_files_to_remote(*args, **kwargs):
        return "/opt/soulstore/instances/runtime/openclaw.json", None

    async def fake_sync_enabled_instance_skills_to_workspace(*args, **kwargs):
        return []

    async def fake_upload_file(*args, **kwargs):
        return None

    monkeypatch.setattr(deploy_service, "_create_deploy_log", fake_create_deploy_log)
    monkeypatch.setattr(deploy_service, "_finish_deploy_log", fake_finish_deploy_log)
    monkeypatch.setattr(deploy_service, "_is_local_ecs", fake_is_local_ecs)
    monkeypatch.setattr(deploy_service, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(deploy_service, "_resolve_plugin_dir", fake_resolve_plugin_dir)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_openclaw_image_on_ecs",
        fake_ensure_openclaw_image_on_ecs,
    )
    monkeypatch.setattr(deploy_service, "_inject_soul_to_workspace", fake_inject_soul_to_workspace)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_soul_agent_image_on_ecs",
        fake_ensure_soul_agent_image_on_ecs,
    )
    monkeypatch.setattr(
        deploy_service.model_svc,
        "get_instance_models",
        fake_get_instance_models,
    )
    monkeypatch.setattr(
        deploy_service.oc_svc,
        "list_openclaw_instances",
        fake_list_openclaw_instances,
    )
    monkeypatch.setattr(
        deploy_service,
        "resolve_effective_openclaw_config",
        fake_resolve_effective_openclaw_config,
    )
    monkeypatch.setattr(
        deploy_service,
        "_write_instance_runtime_files_to_remote",
        fake_write_instance_runtime_files_to_remote,
    )
    monkeypatch.setattr(
        deploy_service,
        "sync_enabled_instance_skills_to_workspace",
        fake_sync_enabled_instance_skills_to_workspace,
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_openclaw_config",
        lambda *args, **kwargs: {"ok": True},
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_compose",
        lambda *args, **kwargs: "services:\n  openclaw-test:\n    image: ghcr.io/openclaw/openclaw:latest\n",
    )
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(deploy_service.ssh_service, "upload_file", fake_upload_file)

    ok = await deploy_service.deploy_instance(
        _FakeDB(),
        instance,
        "ws://127.0.0.1:8000/api/v1/bridge/ws",
    )

    assert ok is True
    install_cmd = next(command for command in commands if "plugins install" in command)
    assert "@dingtalk-real-ai/dingtalk-connector" in install_cmd
    assert "--pin" in install_cmd


@pytest.mark.asyncio
async def test_restart_instance_force_recreates_openclaw_service(monkeypatch: pytest.MonkeyPatch):
    instance_id = uuid.uuid4()
    ecs_id = uuid.uuid4()
    instance = SimpleNamespace(
        id=instance_id,
        ecs_id=ecs_id,
        health={},
        deploy_status="online",
        bridge_connected=True,
    )
    commands: list[str] = []

    async def fake_create_deploy_log(*args, **kwargs):
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_finish_deploy_log(*args, **kwargs):
        return None

    async def fake_find_compose_file(*args, **kwargs):
        return "/opt/soulstore/instances/docker-compose-test.yml"

    async def fake_execute_command(db, target_ecs_id, command, timeout=30, **kwargs):
        assert target_ecs_id == ecs_id
        commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    monkeypatch.setattr(deploy_service, "_create_deploy_log", fake_create_deploy_log)
    monkeypatch.setattr(deploy_service, "_finish_deploy_log", fake_finish_deploy_log)
    monkeypatch.setattr(deploy_service, "_find_compose_file", fake_find_compose_file)
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    ok = await deploy_service.restart_instance(_FakeDB(), instance)

    assert ok is True
    restart_cmd = commands[-1]
    assert "docker compose -f /opt/soulstore/instances/docker-compose-test.yml up -d" in restart_cmd
    assert "--force-recreate --no-deps" in restart_cmd
    assert f"openclaw-{str(instance_id).split('-')[0]}" in restart_cmd


@pytest.mark.asyncio
async def test_deploy_instance_commits_before_long_image_prepare_steps(
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = uuid.uuid4()
    ecs_id = uuid.uuid4()
    instance = SimpleNamespace(
        id=instance_id,
        ecs_id=ecs_id,
        image=SimpleNamespace(image_ref="ghcr.io/openclaw/openclaw:latest"),
        soul_id=None,
        soul_agent_token=None,
        soul_agent_container_name=None,
        gateway_token=None,
        bridge_token="bridge-token",
        model_provider="anthropic",
        model_name="anthropic/claude-sonnet-4-20250514",
        llm_access_mode="gateway",
        endpoints={},
        deploy_status=None,
        docker_compose_hash=None,
        deployed_at=None,
        openclaw_config=None,
        health={},
    )
    fake_db = _FakeTransactionalDB()

    async def fake_create_deploy_log(db, *args, **kwargs):
        db.transaction_open = True
        return SimpleNamespace(id=uuid.uuid4())

    async def fake_finish_deploy_log(*args, **kwargs):
        return None

    async def fake_is_local_ecs(db, *args, **kwargs):
        db.transaction_open = True
        return False

    async def fake_resolve_base_dir(db, *args, **kwargs):
        db.transaction_open = True
        return "/opt/soulstore/instances"

    async def fake_resolve_plugin_dir(db, *args, **kwargs):
        db.transaction_open = True
        return "/opt/soulstore/plugins/soul-bridge"

    async def fake_ensure_registry_login_on_ecs(db, *args, **kwargs):
        if db.transaction_open:
            db.invalid_transaction = True

    async def fake_ensure_openclaw_image_on_ecs(db, *args, **kwargs):
        if db.transaction_open:
            db.invalid_transaction = True

    async def fake_inject_soul_to_workspace(*args, **kwargs):
        return None

    async def fake_ensure_soul_agent_image_on_ecs(*args, **kwargs):
        return None

    async def fake_get_instance_models(*args, **kwargs):
        return []

    async def fake_list_openclaw_instances(*args, **kwargs):
        return [instance]

    async def fake_resolve_effective_openclaw_config(*args, **kwargs):
        return "generated", {"ok": True}, None, {"ok": True}

    async def fake_write_instance_runtime_files_to_remote(*args, **kwargs):
        return "/opt/soulstore/instances/runtime/openclaw.json", None

    async def fake_sync_enabled_instance_skills_to_workspace(*args, **kwargs):
        return []

    async def fake_execute_command(db, target_ecs_id, command, timeout=30, **kwargs):
        assert target_ecs_id == ecs_id
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    async def fake_update_deploy_status(*args, **kwargs):
        return None

    monkeypatch.setattr(deploy_service, "_create_deploy_log", fake_create_deploy_log)
    monkeypatch.setattr(deploy_service, "_finish_deploy_log", fake_finish_deploy_log)
    monkeypatch.setattr(deploy_service, "_is_local_ecs", fake_is_local_ecs)
    monkeypatch.setattr(deploy_service, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(deploy_service, "_resolve_plugin_dir", fake_resolve_plugin_dir)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_registry_login_on_ecs",
        fake_ensure_registry_login_on_ecs,
    )
    monkeypatch.setattr(
        deploy_service,
        "_ensure_openclaw_image_on_ecs",
        fake_ensure_openclaw_image_on_ecs,
    )
    monkeypatch.setattr(deploy_service, "_inject_soul_to_workspace", fake_inject_soul_to_workspace)
    monkeypatch.setattr(
        deploy_service,
        "_ensure_soul_agent_image_on_ecs",
        fake_ensure_soul_agent_image_on_ecs,
    )
    monkeypatch.setattr(
        deploy_service.model_svc,
        "get_instance_models",
        fake_get_instance_models,
    )
    monkeypatch.setattr(
        deploy_service.oc_svc,
        "list_openclaw_instances",
        fake_list_openclaw_instances,
    )
    monkeypatch.setattr(
        deploy_service.oc_svc,
        "update_deploy_status",
        fake_update_deploy_status,
    )
    monkeypatch.setattr(
        deploy_service,
        "resolve_effective_openclaw_config",
        fake_resolve_effective_openclaw_config,
    )
    monkeypatch.setattr(
        deploy_service,
        "_write_instance_runtime_files_to_remote",
        fake_write_instance_runtime_files_to_remote,
    )
    monkeypatch.setattr(
        deploy_service,
        "sync_enabled_instance_skills_to_workspace",
        fake_sync_enabled_instance_skills_to_workspace,
    )
    monkeypatch.setattr(
        deploy_service,
        "generate_compose",
        lambda *args, **kwargs: "services:\n  openclaw-test:\n    image: ghcr.io/openclaw/openclaw:latest\n",
    )
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    ok = await deploy_service.deploy_instance(
        fake_db,
        instance,
        "ws://127.0.0.1:8000/api/v1/bridge/ws",
    )

    assert ok is True
    assert fake_db.commit_calls >= 1
