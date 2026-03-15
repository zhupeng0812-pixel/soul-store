from types import SimpleNamespace
import uuid
import json

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.api import shells as shells_api
from app.db.database import async_session
from app.models.openclaw_instance import OpenClawInstance
from app.services import deploy_service
from app.services import openclaw_config_service as config_svc
from app.utils.crypto import encrypt_credential


def _make_instance(**kwargs):
    defaults = {
        "id": uuid.uuid4(),
        "soul_id": None,
        "gateway_token": encrypt_credential("gateway-token"),
        "bridge_token": "bridge-token",
        "image": None,
        "model_provider": None,
        "model_name": None,
        "llm_access_mode": "gateway",
        "api_key_encrypted": "",
        "deploy_status": "online",
        "bridge_connected": True,
        "health": {},
        "ecs_id": uuid.uuid4(),
        "provision": {},
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_generate_openclaw_config_uses_loopback_and_omits_control_ui():
    instance = OpenClawInstance(
        id=uuid.uuid4(),
        name="baseline-test",
        shell_type="openclaw",
        gateway_token=encrypt_credential("gateway-token"),
        bridge_token="bridge-token",
        model_provider="openai",
        model_name="openai/gpt-4o-mini",
        api_key_encrypted=encrypt_credential("openai-key"),
    )

    config = deploy_service.generate_openclaw_config(
        instance,
        "ws://core.example/api/v1/bridge/ws",
        instance_models=None,
    )

    assert config["gateway"]["bind"] == "loopback"
    assert config["gateway"]["controlUi"] == {"enabled": False}


def test_build_runtime_config_artifacts_extracts_generated_secrets_into_env():
    instance = _make_instance()
    config = {
        "models": {
            "providers": {
                "openai": {
                    "apiKey": "openai-key",
                    "baseUrl": "https://api.openai.com/v1",
                }
            }
        },
        "gateway": {
            "auth": {
                "token": "gateway-token",
            }
        },
        "plugins": {
            "entries": {
                "soul-bridge": {
                    "config": {
                        "bridge": {
                            "token": "bridge-token",
                        },
                        "gateway": {
                            "token": "gateway-token",
                        },
                    }
                }
            }
        },
        "channels": {
            "feishu": {
                "accounts": {
                    "main": {
                        "appSecret": "feishu-secret",
                        "verificationToken": "verify-token",
                        "encryptKey": "encrypt-key",
                    }
                }
            },
            "discord": {
                "token": "discord-token",
            },
            config_svc.DINGTALK_CONNECTOR_NAME: {
                "clientSecret": "ding-secret",
                "gatewayToken": "slk-dingtalk-key",
                "gatewayBaseUrl": "http://core.example/api/v1/llm-gateway",
            },
        },
    }

    runtime_config, runtime_env = deploy_service._build_runtime_config_artifacts(
        instance,
        config,
        "generated",
    )

    assert runtime_env["OPENCLAW_GATEWAY_TOKEN"] == "gateway-token"
    assert runtime_env["SOULSTORE_BRIDGE_TOKEN"] == "bridge-token"
    assert runtime_env["OPENAI_API_KEY"] == "openai-key"
    assert runtime_env["OPENCLAW_FEISHU_MAIN_APP_SECRET"] == "feishu-secret"
    assert runtime_env["OPENCLAW_FEISHU_MAIN_VERIFICATION_TOKEN"] == "verify-token"
    assert runtime_env["OPENCLAW_FEISHU_MAIN_ENCRYPT_KEY"] == "encrypt-key"
    assert runtime_env["OPENCLAW_DISCORD_TOKEN"] == "discord-token"
    assert runtime_env["OPENCLAW_DINGTALK_CLIENT_SECRET"] == "ding-secret"
    assert runtime_env["OPENCLAW_DINGTALK_GATEWAY_TOKEN"] == "slk-dingtalk-key"

    assert runtime_config["gateway"]["auth"]["token"] == "${OPENCLAW_GATEWAY_TOKEN}"
    assert runtime_config["plugins"]["entries"]["soul-bridge"]["config"]["bridge"]["token"] == "${SOULSTORE_BRIDGE_TOKEN}"
    assert runtime_config["plugins"]["entries"]["soul-bridge"]["config"]["gateway"]["token"] == "${OPENCLAW_GATEWAY_TOKEN}"
    assert runtime_config["models"]["providers"]["openai"]["apiKey"] == "${OPENAI_API_KEY}"
    assert runtime_config["channels"]["feishu"]["accounts"]["main"]["appSecret"] == "${OPENCLAW_FEISHU_MAIN_APP_SECRET}"
    assert runtime_config["channels"]["discord"]["token"] == "${OPENCLAW_DISCORD_TOKEN}"
    assert runtime_config["channels"][config_svc.DINGTALK_CONNECTOR_NAME]["clientSecret"] == "${OPENCLAW_DINGTALK_CLIENT_SECRET}"
    assert runtime_config["channels"][config_svc.DINGTALK_CONNECTOR_NAME]["gatewayToken"] == "${OPENCLAW_DINGTALK_GATEWAY_TOKEN}"


@pytest.mark.asyncio
async def test_build_generated_openclaw_config_provisions_dingtalk_gateway_key_in_direct_mode(
    monkeypatch: pytest.MonkeyPatch,
):
    instance = _make_instance(
        name="ding-direct",
        owner_id=uuid.uuid4(),
        llm_access_mode="direct",
        llm_client_key_id=None,
    )
    config_svc.save_channel_settings(
        instance,
        {
            "dingtalk": {
                "enabled": True,
                "client_id": "ding-client",
                "client_secret": "ding-secret",
                "session_timeout_ms": 900000,
            },
        },
    )

    managed_key_id = uuid.uuid4()
    managed_key = SimpleNamespace(
        id=managed_key_id,
        user_id=instance.owner_id,
        key_secret_encrypted=encrypt_credential("slk-dingtalk-key"),
    )

    class FakeAsyncSession:
        def __init__(self):
            self.flush_calls = 0

        async def flush(self):
            self.flush_calls += 1

        async def get(self, *args, **kwargs):
            return None

    fake_db = FakeAsyncSession()

    async def fake_get_instance_models(db, instance_id):
        return []

    async def fake_get_key(db, key_id):
        return None

    async def fake_find_managed_openclaw_key_for_instance(db, instance_id):
        return None

    async def fake_ensure_managed_openclaw_key(db, user_id, instance_id, instance_name):
        assert user_id == instance.owner_id
        assert instance_id == instance.id
        assert instance_name == instance.name
        return managed_key

    monkeypatch.setattr(deploy_service.model_svc, "get_instance_models", fake_get_instance_models)
    monkeypatch.setattr(deploy_service.llm_key_svc, "get_key", fake_get_key)
    monkeypatch.setattr(
        deploy_service.llm_key_svc,
        "find_managed_openclaw_key_for_instance",
        fake_find_managed_openclaw_key_for_instance,
    )
    monkeypatch.setattr(
        deploy_service.llm_key_svc,
        "ensure_managed_openclaw_key",
        fake_ensure_managed_openclaw_key,
    )

    config = await deploy_service.build_generated_openclaw_config(
        fake_db,
        instance,
        "ws://core.example/api/v1/bridge/ws",
    )

    channel = config["channels"][config_svc.DINGTALK_CONNECTOR_NAME]
    assert instance.llm_client_key_id == managed_key_id
    assert fake_db.flush_calls == 1
    assert channel["gatewayBaseUrl"] == "http://core.example/api/v1/llm-gateway"
    assert channel["gatewayToken"] == "slk-dingtalk-key"


def test_build_runtime_config_artifacts_manual_mode_reuses_saved_placeholder_env():
    instance = _make_instance(
        provision={
            "openclaw_settings": {
                "manual_secret_env": {
                    "STEP_3_5_FLASH_API_KEY": "step-secret",
                    "VERTEX_API_KEY": "vertex-secret",
                }
            }
        }
    )
    config = {
        "models": {
            "providers": {
                "step-3.5-flash": {"apiKey": "${STEP_3_5_FLASH_API_KEY}"},
                "vertex": {"apiKey": "${VERTEX_API_KEY}"},
            }
        }
    }

    runtime_config, runtime_env = deploy_service._build_runtime_config_artifacts(
        instance,
        config,
        "manual",
    )

    assert runtime_env["STEP_3_5_FLASH_API_KEY"] == "step-secret"
    assert runtime_env["VERTEX_API_KEY"] == "vertex-secret"
    assert runtime_config["models"]["providers"]["step-3.5-flash"]["apiKey"] == "${STEP_3_5_FLASH_API_KEY}"
    assert runtime_config["models"]["providers"]["vertex"]["apiKey"] == "${VERTEX_API_KEY}"


def test_update_manual_secret_env_backfills_from_generated_config():
    instance = _make_instance()
    generated_config = {
        "models": {
            "providers": {
                "step-3.5-flash": {"apiKey": "step-secret"},
                "vertex": {"apiKey": "vertex-secret"},
            }
        }
    }
    manual_config = {
        "models": {
            "providers": {
                "step-3.5-flash": {"apiKey": "${STEP_3_5_FLASH_API_KEY}"},
                "vertex": {"apiKey": "${VERTEX_API_KEY}"},
            }
        }
    }

    manual_env = deploy_service.update_manual_secret_env(instance, manual_config, generated_config)

    assert manual_env == {
        "STEP_3_5_FLASH_API_KEY": "step-secret",
        "VERTEX_API_KEY": "vertex-secret",
    }
    assert config_svc.get_manual_secret_env(instance) == manual_env


@pytest.mark.asyncio
async def test_write_instance_runtime_files_flushes_content_before_local_upload(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path,
):
    instance = _make_instance(ecs_id=uuid.uuid4())
    uploads: dict[str, str] = {}

    async def fake_resolve_base_dir(*args, **kwargs):
        return str(tmp_path)

    async def fake_execute_command(*args, **kwargs):
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    async def fake_upload_file(db, ecs_id, local_path, remote_path):
        uploads[remote_path] = open(local_path, encoding="utf-8").read()

    monkeypatch.setattr(deploy_service, "_resolve_base_dir", fake_resolve_base_dir)
    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)
    monkeypatch.setattr(deploy_service.ssh_service, "upload_file", fake_upload_file)

    remote_path, error = await deploy_service._write_instance_runtime_files_to_remote(
        object(),
        instance,
        {"hello": "world"},
        "manual",
        sidecar_env={"SOUL_AGENT_INSTANCE_ID": str(instance.id)},
    )

    assert error is None
    assert remote_path is not None
    assert json.loads(uploads[remote_path]) == {"hello": "world"}
    assert "OPENCLAW_GATEWAY_TOKEN=gateway-token" in uploads[str(tmp_path / str(instance.id) / deploy_service.RUNTIME_ENV_NAME)]
    assert "SOUL_AGENT_INSTANCE_ID" in uploads[str(tmp_path / str(instance.id) / deploy_service.SIDECAR_ENV_NAME)]


@pytest.mark.asyncio
async def test_apply_runtime_config_if_running_restarts_instance(monkeypatch: pytest.MonkeyPatch):
    instance = _make_instance(deploy_status="needs_redeploy", bridge_connected=True)

    async def fake_restart(db, inst):
        inst.deploy_status = "deployed"
        inst.bridge_connected = False
        return True

    monkeypatch.setattr(deploy_service, "restart_instance", fake_restart)

    applied, action, error = await deploy_service.apply_runtime_config_if_running(
        object(),
        instance,
        was_running=True,
    )

    assert applied is True
    assert action == "restart"
    assert error is None
    assert instance.deploy_status == "deployed"
    assert instance.bridge_connected is False


@pytest.mark.asyncio
async def test_resolve_plugin_dir_raises_for_local_ecs_when_plugin_build_missing(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(deploy_service, "_resolve_local_plugin_build_dir", lambda: None)

    with pytest.raises(RuntimeError, match="local soul-bridge plugin build not found"):
        await deploy_service._resolve_plugin_dir(object(), uuid.uuid4(), True)


@pytest.mark.asyncio
async def test_ensure_runtime_plugins_on_remote_skips_when_runtime_image_missing(
    monkeypatch: pytest.MonkeyPatch,
):
    instance = _make_instance(
        ecs_id=uuid.uuid4(),
        image=SimpleNamespace(image_ref="ghcr.io/openclaw/openclaw:latest"),
    )
    commands: list[str] = []

    async def fake_execute_command(db, target_ecs_id, command, timeout=30):
        commands.append(command)
        return SimpleNamespace(exit_code=1, stdout="", stderr="missing image")

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    error = await deploy_service._ensure_runtime_plugins_on_remote(
        object(),
        instance,
        {"channels": {config_svc.DINGTALK_CONNECTOR_NAME: {"enabled": True}}},
        base_dir="/tmp/soulstore",
    )

    assert error is None
    assert commands
    assert "docker image inspect" in commands[0]


async def _create_openclaw_instance(client_with_auth: AsyncClient) -> str:
    suffix = str(uuid.uuid4())[:8]
    ecs_resp = await client_with_auth.post(
        "/api/v1/ecs",
        json={
            "name": f"baseline-ecs-{suffix}",
            "provider": "aliyun",
            "ssh": {
                "host": "10.0.0.2",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "test123",
            },
        },
    )
    assert ecs_resp.status_code in (200, 201), ecs_resp.text
    ecs_id = ecs_resp.json()["id"]

    instance_resp = await client_with_auth.post(
        "/api/v1/shells/openclaw",
        json={
            "name": f"baseline-instance-{suffix}",
            "ecs_id": ecs_id,
            "model_provider": "openai",
            "model_name": "openai/gpt-4o-mini",
        },
    )
    assert instance_resp.status_code == 201, instance_resp.text
    return instance_resp.json()["id"]


@pytest.mark.asyncio
async def test_get_openclaw_channel_settings_returns_config_mode(
    client_with_auth: AsyncClient,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async with async_session() as db:
        instance = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        config_svc.save_manual_config(instance, "manual", {"gateway": {"port": 18789}})
        await db.commit()

    resp = await client_with_auth.get(f"/api/v1/shells/openclaw/{instance_id}/channels")

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["config_mode"] == "manual"
    assert data["feishu"]["enabled"] is False
    assert data["discord"]["enabled"] is False
    assert data["dingtalk"]["enabled"] is False


@pytest.mark.asyncio
async def test_update_openclaw_channel_settings_rejects_manual_mode_without_side_effects(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async with async_session() as db:
        instance = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        config_svc.save_manual_config(instance, "manual", {"gateway": {"port": 18789}})
        await db.commit()

    async def fail_update_channel_settings(*args, **kwargs):
        raise AssertionError("update_channel_settings should not be called in manual mode")

    async def fail_sync_effective_openclaw_config_to_remote(*args, **kwargs):
        raise AssertionError("sync_effective_openclaw_config_to_remote should not be called in manual mode")

    async def fail_apply_runtime_config_if_running(*args, **kwargs):
        raise AssertionError("apply_runtime_config_if_running should not be called in manual mode")

    monkeypatch.setattr(shells_api.oc_svc, "update_channel_settings", fail_update_channel_settings)
    monkeypatch.setattr(
        deploy_service,
        "sync_effective_openclaw_config_to_remote",
        fail_sync_effective_openclaw_config_to_remote,
    )
    monkeypatch.setattr(
        deploy_service,
        "apply_runtime_config_if_running",
        fail_apply_runtime_config_if_running,
    )

    resp = await client_with_auth.put(
        f"/api/v1/shells/openclaw/{instance_id}/channels",
        json={
            "feishu": {
                "enabled": True,
                "app_id": "cli-feishu",
                "app_secret": "feishu-secret",
            }
        },
    )

    assert resp.status_code == 409, resp.text
    assert "manual" in resp.json()["detail"]

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        assert config_svc.get_config_mode(reloaded) == "manual"
        assert config_svc.get_channel_settings(reloaded) == {
            "feishu": {},
            "dingtalk": {},
            "discord": {},
        }


@pytest.mark.asyncio
async def test_update_openclaw_json_config_returns_runtime_apply_fields(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async with async_session() as db:
        instance = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        instance.deploy_status = "online"
        instance.gateway_token = encrypt_credential("gateway-token")
        instance.bridge_token = f"bridge-token-{instance.id.hex[:8]}"
        await db.commit()

    async def fake_resolve_effective_openclaw_config(db, instance, bridge_ws_url):
        bridge_token = instance.bridge_token
        config = {
            "models": {
                "providers": {
                    "step": {
                        "apiKey": "raw-step-key",
                    }
                }
            },
            "gateway": {
                "bind": "loopback",
                "auth": {"token": "gateway-token"},
            },
            "plugins": {
                "entries": {
                    "soul-bridge": {
                        "config": {
                            "bridge": {"token": bridge_token},
                            "gateway": {"token": "gateway-token"},
                        }
                    }
                }
            },
        }
        return "generated", config, None, config

    async def fake_sync_effective_openclaw_config_to_remote(db, instance, config, **kwargs):
        return f"/opt/soulstore/instances/{instance.id}/config/openclaw.json", None

    async def fake_apply_runtime_config_if_running(db, instance, *, was_running):
        assert was_running is True
        instance.deploy_status = "deployed"
        return True, "restart", None

    monkeypatch.setattr(deploy_service, "resolve_effective_openclaw_config", fake_resolve_effective_openclaw_config)
    monkeypatch.setattr(deploy_service, "sync_effective_openclaw_config_to_remote", fake_sync_effective_openclaw_config_to_remote)
    monkeypatch.setattr(deploy_service, "apply_runtime_config_if_running", fake_apply_runtime_config_if_running)

    resp = await client_with_auth.put(
        f"/api/v1/shells/openclaw/{instance_id}/openclaw-config",
        json={"mode": "generated", "config": None},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["remote_synced"] is True
    assert data["runtime_applied"] is True
    assert data["runtime_apply_action"] == "restart"
    assert data["runtime_apply_error"] is None
    assert data["generated_config"]["models"]["providers"]["step"]["apiKey"] == "${STEP_API_KEY}"
    assert data["effective_config"]["gateway"]["auth"]["token"] == "${OPENCLAW_GATEWAY_TOKEN}"

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        assert reloaded.deploy_status == "deployed"
        assert reloaded.openclaw_config["models"]["providers"]["step"]["apiKey"] == "${STEP_API_KEY}"


@pytest.mark.asyncio
async def test_deploy_endpoint_queues_background_task(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    queued: list[tuple[uuid.UUID, str]] = []

    def fake_start_background_openclaw_deploy(instance_id_arg: uuid.UUID, core_ws_url: str):
        queued.append((instance_id_arg, core_ws_url))

    monkeypatch.setattr(shells_api, "_start_background_openclaw_deploy", fake_start_background_openclaw_deploy)

    resp = await client_with_auth.post(f"/api/v1/shells/openclaw/{instance_id}/deploy")

    assert resp.status_code == 200, resp.text
    assert resp.json()["deploy_status"] == "configuring"
    assert resp.json()["health"] == {"status": "queued"}
    assert queued
    assert str(queued[0][0]) == instance_id

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        assert reloaded.deploy_status == "configuring"
        assert reloaded.health == {"status": "queued"}


@pytest.mark.asyncio
async def test_patch_browser_enabled_persists_into_generated_openclaw_config(
    client_with_auth: AsyncClient,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    resp = await client_with_auth.patch(
        f"/api/v1/shells/openclaw/{instance_id}",
        json={"browser_enabled": True},
    )

    assert resp.status_code == 200, resp.text
    assert resp.json()["provision"]["openclaw_settings"]["agent_defaults"]["browser_enabled"] is True

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        assert reloaded.provision["openclaw_settings"]["agent_defaults"]["browser_enabled"] is True

        config = deploy_service.generate_openclaw_config(
            reloaded,
            "ws://core.example/api/v1/bridge/ws",
            instance_models=None,
        )

    assert config["browser"]["enabled"] is True


@pytest.mark.asyncio
async def test_deploy_endpoint_does_not_queue_duplicate_background_task(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)
    call_counter = {"count": 0}

    def fake_start_background_openclaw_deploy(instance_id_arg: uuid.UUID, core_ws_url: str):
        call_counter["count"] += 1

    monkeypatch.setattr(shells_api, "_start_background_openclaw_deploy", fake_start_background_openclaw_deploy)

    async with async_session() as db:
        instance = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        instance.deploy_status = "deploying"
        await db.commit()

    resp = await client_with_auth.post(f"/api/v1/shells/openclaw/{instance_id}/deploy")

    assert resp.status_code == 200, resp.text
    assert resp.json()["deploy_status"] == "deploying"
    assert call_counter["count"] == 0


@pytest.mark.asyncio
async def test_build_generated_openclaw_config_recovers_managed_key_from_instance_metadata(
    client_with_auth: AsyncClient,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async with async_session() as db:
        instance = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        expected_key_id = instance.llm_client_key_id
        assert expected_key_id is not None
        instance.owner_id = None
        instance.llm_client_key_id = None
        await db.commit()

    async with async_session() as db:
        instance = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        config = await deploy_service.build_generated_openclaw_config(
            db,
            instance,
            "ws://core.example/api/v1/bridge/ws",
        )
        await db.commit()

    assert "platform" in config["models"]["providers"]
    assert config["models"]["providers"]["platform"]["api"] == "openai-completions"
    assert config["agents"]["defaults"]["model"]["primary"].startswith("platform/")

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        assert reloaded.owner_id is not None
        assert reloaded.llm_client_key_id == expected_key_id


@pytest.mark.asyncio
async def test_background_deploy_marks_instance_failed_when_task_crashes(
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    async with async_session() as db:
        instance = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        instance.deploy_status = "configuring"
        await db.commit()

    async def fake_deploy_instance(db, instance, core_ws_url):
        raise RuntimeError("boom")

    monkeypatch.setattr(shells_api.deploy_service, "deploy_instance", fake_deploy_instance)

    await shells_api._deploy_openclaw_instance_in_background(
        uuid.UUID(instance_id),
        "ws://core.example/api/v1/bridge/ws",
    )

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        assert reloaded.deploy_status == "failed"
        assert reloaded.health == {"error": "Deploy task crashed: boom"}
