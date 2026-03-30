from types import SimpleNamespace
import uuid
import json

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.api import shells as shells_api
from app.auth.deps import get_current_user
from app.db.database import async_session
from app.db.database import get_db
from app.main import app
from app.models.openclaw_instance import OpenClawInstance
from app.services import deploy_service
from app.services import openclaw_config_service as config_svc
from app.services import openclaw_secret_env_service as secret_env_svc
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
    assert config["skills"]["entries"]["summarize"] == {"enabled": True}


def test_generate_openclaw_config_persists_enabled_platform_skills():
    instance = _make_instance()
    instance_skills = [
        SimpleNamespace(
            enabled=True,
            config={"feed": "https://example.com/rss"},
            skill=SimpleNamespace(slug="blogwatcher"),
        ),
        SimpleNamespace(
            enabled=False,
            config={"foo": "bar"},
            skill=SimpleNamespace(slug="disabled-skill"),
        ),
    ]

    config = deploy_service.generate_openclaw_config(
        instance,
        "ws://core.example/api/v1/bridge/ws",
        instance_models=None,
        instance_skills=instance_skills,
    )

    assert config["skills"]["entries"]["blogwatcher"] == {
        "enabled": True,
        "config": {"feed": "https://example.com/rss"},
    }
    assert "disabled-skill" not in config["skills"]["entries"]
    assert config["skills"]["entries"]["summarize"] == {"enabled": True}


def test_generate_openclaw_config_respects_saved_bundled_skill_disable():
    instance = _make_instance(
        provision={
            "openclaw_settings": {
                "bundled_skills": {
                    "summarize": {
                        "enabled": False,
                    }
                }
            }
        }
    )

    config = deploy_service.generate_openclaw_config(
        instance,
        "ws://core.example/api/v1/bridge/ws",
        instance_models=None,
    )

    assert config["skills"]["entries"]["summarize"] == {"enabled": False}


def test_generate_openclaw_config_omits_web_search_by_default():
    instance = _make_instance()

    config = deploy_service.generate_openclaw_config(
        instance,
        "ws://core.example/api/v1/bridge/ws",
        instance_models=None,
    )

    assert "web" not in config["tools"]


def test_generate_openclaw_config_includes_kimi_web_search_when_enabled():
    instance = _make_instance(
        provision={
            "openclaw_settings": {
                "runtime": {
                    "kimi_web_search_enabled": True,
                }
            }
        }
    )

    config = deploy_service.generate_openclaw_config(
        instance,
        "ws://core.example/api/v1/bridge/ws",
        instance_models=None,
        web_search_config=deploy_service.org_web_search_svc.ResolvedOpenClawWebSearchConfig(
            provider="kimi",
            plugin_id="moonshot",
            api_env_name="MOONSHOT_API_KEY",
            api_key="kimi-org-key",
            base_url="https://api.moonshot.cn/v1",
            model="moonshot-v1-128k",
            source="org",
        ),
    )

    assert config["tools"]["web"]["search"] == {
        "enabled": True,
        "provider": "kimi",
    }
    assert "moonshot" in config["plugins"]["allow"]
    assert config["plugins"]["entries"]["moonshot"]["config"]["webSearch"] == {
        "apiKey": "${MOONSHOT_API_KEY}",
        "baseUrl": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-128k",
    }


def test_generate_compose_uses_tcp_healthcheck_for_openclaw_gateway():
    instance = _make_instance()

    compose = deploy_service.generate_compose([instance], ecs_id=uuid.uuid4())

    assert "node openclaw.mjs health" not in compose
    assert "node:net" in compose
    assert "port:18789" in compose
    assert "start_period: 45s" in compose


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
                    config_svc.FEISHU_DEFAULT_ACCOUNT_ID: {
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
                "gatewayToken": "gateway-token",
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
    assert runtime_env["OPENCLAW_FEISHU_DEFAULT_APP_SECRET"] == "feishu-secret"
    assert runtime_env["OPENCLAW_FEISHU_DEFAULT_VERIFICATION_TOKEN"] == "verify-token"
    assert runtime_env["OPENCLAW_FEISHU_DEFAULT_ENCRYPT_KEY"] == "encrypt-key"
    assert runtime_env["OPENCLAW_DISCORD_TOKEN"] == "discord-token"
    assert runtime_env["OPENCLAW_DINGTALK_CLIENT_SECRET"] == "ding-secret"

    assert runtime_config["gateway"]["auth"]["token"] == "${OPENCLAW_GATEWAY_TOKEN}"
    assert runtime_config["plugins"]["entries"]["soul-bridge"]["config"]["bridge"]["token"] == "${SOULSTORE_BRIDGE_TOKEN}"
    assert runtime_config["plugins"]["entries"]["soul-bridge"]["config"]["gateway"]["token"] == "${OPENCLAW_GATEWAY_TOKEN}"
    assert runtime_config["models"]["providers"]["openai"]["apiKey"] == "${OPENAI_API_KEY}"
    assert runtime_config["channels"]["feishu"]["accounts"][config_svc.FEISHU_DEFAULT_ACCOUNT_ID]["appSecret"] == "${OPENCLAW_FEISHU_DEFAULT_APP_SECRET}"
    assert runtime_config["channels"]["discord"]["token"] == "${OPENCLAW_DISCORD_TOKEN}"
    assert runtime_config["channels"][config_svc.DINGTALK_CONNECTOR_NAME]["clientSecret"] == "${OPENCLAW_DINGTALK_CLIENT_SECRET}"


def test_build_runtime_config_artifacts_merges_generated_seed_env_placeholders():
    instance = _make_instance()
    config = {
        "tools": {
            "web": {
                "search": {
                    "enabled": True,
                    "provider": "kimi",
                }
            }
        },
        "plugins": {
            "allow": ["moonshot"],
            "entries": {
                "moonshot": {
                    "config": {
                        "webSearch": {
                            "apiKey": "${MOONSHOT_API_KEY}",
                            "baseUrl": "https://api.moonshot.cn/v1",
                            "model": "moonshot-v1-128k",
                        }
                    }
                }
            }
        },
    }

    runtime_config, runtime_env = deploy_service._build_runtime_config_artifacts(
        instance,
        config,
        "generated",
        seed_runtime_env={"MOONSHOT_API_KEY": "org-kimi-key"},
    )

    assert runtime_env["MOONSHOT_API_KEY"] == "org-kimi-key"
    assert runtime_config["plugins"]["entries"]["moonshot"]["config"]["webSearch"]["apiKey"] == "${MOONSHOT_API_KEY}"
    assert runtime_config["plugins"]["entries"]["moonshot"]["config"]["webSearch"]["baseUrl"] == "https://api.moonshot.cn/v1"
    assert runtime_config["plugins"]["entries"]["moonshot"]["config"]["webSearch"]["model"] == "moonshot-v1-128k"


def test_build_channel_plugin_bootstrap_config_strips_external_plugin_refs():
    config = {
        "channels": {
            "feishu": {"enabled": True},
            config_svc.DINGTALK_CONNECTOR_NAME: {"enabled": True},
        },
        "plugins": {
            "allow": ["soul-bridge", config_svc.DINGTALK_CONNECTOR_NAME],
            "entries": {
                "soul-bridge": {"enabled": True},
                config_svc.DINGTALK_CONNECTOR_NAME: {"enabled": True},
            },
            "installs": {
                config_svc.DINGTALK_CONNECTOR_NAME: {
                    "spec": config_svc.DINGTALK_CONNECTOR_SPEC,
                }
            },
        },
    }

    bootstrap = deploy_service._build_channel_plugin_bootstrap_config(
        config,
        plugin_ids=[config_svc.DINGTALK_CONNECTOR_NAME],
    )

    assert "channels" not in bootstrap
    assert "plugins" not in bootstrap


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

    async def fake_upload_file(db, ecs_id, local_path, remote_path, **kwargs):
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

    async def fake_restart(db, inst, *, config=None):
        assert config == {"channels": {"feishu": {"enabled": True}}}
        inst.deploy_status = "deployed"
        inst.bridge_connected = False
        return True

    monkeypatch.setattr(deploy_service, "restart_instance", fake_restart)

    applied, action, error = await deploy_service.apply_runtime_config_if_running(
        object(),
        instance,
        was_running=True,
        config={"channels": {"feishu": {"enabled": True}}},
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
async def test_ensure_channel_plugins_ready_uses_bundled_feishu_and_cleans_stale_dir(
    monkeypatch: pytest.MonkeyPatch,
):
    instance = _make_instance(ecs_id=uuid.uuid4())
    executed: list[str] = []

    async def fake_execute_command(db, ecs_id, command, timeout=0, **kwargs):
        executed.append(command)
        if f"rm -rf /opt/soulstore/instances/{instance.id}/config/extensions/feishu" in command:
            return SimpleNamespace(exit_code=0, stdout="", stderr="")
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)

    log = await deploy_service.ensure_channel_plugins_ready(
        object(),
        instance,
        config={"channels": {"feishu": {"enabled": True}}},
        base_dir="/opt/soulstore/instances",
        plugin_dir="/opt/soulstore/plugins/soul-bridge",
    )

    assert log == "feishu: bundled"
    assert any(f"rm -rf /opt/soulstore/instances/{instance.id}/config/extensions/feishu" in item for item in executed)
    assert not any("plugins info feishu" in item for item in executed)
    assert not any("plugins install --pin @openclaw/feishu" in item for item in executed)
    assert not any("--env-file /opt/soulstore/instances/" in item for item in executed)


@pytest.mark.asyncio
async def test_ensure_channel_plugins_ready_installs_missing_external_plugin(monkeypatch: pytest.MonkeyPatch):
    instance = _make_instance(ecs_id=uuid.uuid4())
    executed: list[str] = []
    seen = {"dingtalk": False}

    async def fake_execute_command(db, ecs_id, command, timeout=0, **kwargs):
        executed.append(command)
        if f"rm -f /opt/soulstore/instances/{instance.id}/config/openclaw.plugins-bootstrap.json" in command:
            return SimpleNamespace(exit_code=0, stdout="", stderr="")
        if f"test -f /opt/soulstore/instances/{instance.id}/config/extensions/{config_svc.DINGTALK_CONNECTOR_NAME}/openclaw.plugin.json" in command:
            return SimpleNamespace(
                exit_code=0 if seen["dingtalk"] else 1,
                stdout="",
                stderr="",
            )
        if f"plugins install --pin {config_svc.DINGTALK_CONNECTOR_SPEC}" in command:
            seen["dingtalk"] = True
            return SimpleNamespace(exit_code=0, stdout="installed", stderr="")
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    monkeypatch.setattr(deploy_service.ssh_service, "execute_command", fake_execute_command)
    uploaded: dict[str, dict] = {}

    async def fake_upload_file(db, ecs_id, local_path, remote_path, **kwargs):
        uploaded[remote_path] = json.loads(open(local_path, encoding="utf-8").read())

    monkeypatch.setattr(deploy_service.ssh_service, "upload_file", fake_upload_file)

    log = await deploy_service.ensure_channel_plugins_ready(
        object(),
        instance,
        config={
            "channels": {
                config_svc.DINGTALK_CONNECTOR_NAME: {"enabled": True},
                "feishu": {"enabled": True},
            },
            "plugins": {
                "allow": ["soul-bridge", config_svc.DINGTALK_CONNECTOR_NAME],
                "entries": {
                    "soul-bridge": {"enabled": True},
                    config_svc.DINGTALK_CONNECTOR_NAME: {"enabled": True},
                },
                "installs": {
                    config_svc.DINGTALK_CONNECTOR_NAME: {
                        "spec": config_svc.DINGTALK_CONNECTOR_SPEC,
                    }
                },
            },
        },
        base_dir="/opt/soulstore/instances",
        plugin_dir="/opt/soulstore/plugins/soul-bridge",
    )
    assert f"{config_svc.DINGTALK_CONNECTOR_NAME}: install attempted" in log
    assert f"{config_svc.DINGTALK_CONNECTOR_NAME}: installed" in log
    assert any(f"plugins install --pin {config_svc.DINGTALK_CONNECTOR_SPEC}" in item for item in executed)
    assert any("--env-file /opt/soulstore/instances/" in item for item in executed)
    assert any("openclaw.plugins-bootstrap.json" in item for item in executed)
    assert any(f"test -f /opt/soulstore/instances/{instance.id}/config/extensions/{config_svc.DINGTALK_CONNECTOR_NAME}/openclaw.plugin.json" in item for item in executed)
    bootstrap_remote_path = f"/opt/soulstore/instances/{instance.id}/config/openclaw.plugins-bootstrap.json"
    assert bootstrap_remote_path in uploaded
    assert "channels" not in uploaded[bootstrap_remote_path]
    assert "plugins" not in uploaded[bootstrap_remote_path]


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
async def test_update_openclaw_secret_env_syncs_runtime_env_and_applies_when_running(
    client: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    instance = SimpleNamespace(
        id=uuid.uuid4(),
        provision={},
        deploy_status="deployed",
        gateway_token=encrypt_credential("gateway-token"),
        bridge_token="bridge-token",
        ecs_id=uuid.uuid4(),
        org_id=None,
        owner_id=None,
    )
    instance_id = str(instance.id)

    captured: dict[str, object] = {}
    fake_db = SimpleNamespace()

    async def fake_commit():
        return None

    fake_db.commit = fake_commit

    async def fake_resolve_effective_openclaw_config(db, instance_arg, core_bridge_ws_url):
        generated = {
            "gateway": {
                "auth": {"token": "gateway-token"},
            },
            "plugins": {
                "entries": {
                    "soul-bridge": {
                        "config": {
                            "bridge": {"token": instance_arg.bridge_token},
                            "gateway": {"token": "gateway-token"},
                        }
                    }
                }
            },
        }
        return "generated", generated, None, generated

    async def fake_resolve_instance_runtime_seed_env(
        db,
        instance_arg,
        *,
        mode,
        generated_config,
        effective_config,
    ):
        captured["saved_values"] = secret_env_svc.get_secret_env_values(instance_arg)
        captured["mode"] = mode
        captured["generated_config"] = generated_config
        captured["effective_config"] = effective_config
        return {
            "OPENCLAW_GATEWAY_TOKEN": "gateway-token",
            "NEW_API_KEY": captured["saved_values"]["NEW_API_KEY"],
        }

    async def fake_sync_effective_openclaw_config_to_remote(
        db,
        instance_arg,
        config,
        *,
        seed_runtime_env=None,
        ensure_plugins=False,
    ):
        captured["sync_config"] = config
        captured["seed_runtime_env"] = seed_runtime_env
        captured["ensure_plugins"] = ensure_plugins
        return f"/opt/soulstore/instances/{instance_arg.id}/runtime.env", None

    async def fake_apply_runtime_config_if_running(db, instance_arg, *, was_running, config=None):
        captured["was_running"] = was_running
        captured["apply_config"] = config
        return True, "restart", None

    async def fake_get_current_user():
        return SimpleNamespace(
            id=uuid.uuid4(),
            org_id=None,
            type="admin",
            role_ids=[],
            status="active",
        )

    async def fake_get_db():
        yield fake_db

    async def fake_get_openclaw_instance(db, shell_id, org_id=None, owner_id=None):
        assert str(shell_id) == instance_id
        return instance

    async def fake_resolve_instance_bridge_ws_url(db, instance_arg):
        captured["bridge_instance_id"] = str(instance_arg.id)
        return "ws://core.example/api/v1/bridge/ws"

    app.dependency_overrides[get_current_user] = fake_get_current_user
    app.dependency_overrides[get_db] = fake_get_db
    monkeypatch.setattr(deploy_service, "resolve_effective_openclaw_config", fake_resolve_effective_openclaw_config)
    monkeypatch.setattr(deploy_service, "resolve_instance_runtime_seed_env", fake_resolve_instance_runtime_seed_env)
    monkeypatch.setattr(
        deploy_service,
        "sync_effective_openclaw_config_to_remote",
        fake_sync_effective_openclaw_config_to_remote,
    )
    monkeypatch.setattr(deploy_service, "apply_runtime_config_if_running", fake_apply_runtime_config_if_running)
    monkeypatch.setattr(shells_api.oc_svc, "get_openclaw_instance", fake_get_openclaw_instance)
    monkeypatch.setattr(shells_api, "_resolve_instance_bridge_ws_url", fake_resolve_instance_bridge_ws_url)

    try:
        resp = await client.put(
            f"/api/v1/shells/openclaw/{instance_id}/secret-env",
            json={
                "values": {
                    "NEW_API_KEY": "new-secret",
                }
            },
        )
    finally:
        app.dependency_overrides.pop(get_current_user, None)
        app.dependency_overrides.pop(get_db, None)

    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["items"] == [
        {
            "key": "NEW_API_KEY",
            "has_value": True,
            "masked": "********",
            "source": "instance",
        }
    ]
    assert data["remote_synced"] is True
    assert data["remote_path"] == f"/opt/soulstore/instances/{instance_id}/runtime.env"
    assert data["runtime_applied"] is True
    assert data["runtime_apply_action"] == "restart"
    assert data["runtime_apply_error"] is None
    assert data["remote_sync_error"] is None
    assert captured["saved_values"] == {"NEW_API_KEY": "new-secret"}
    assert captured["seed_runtime_env"] == {
        "OPENCLAW_GATEWAY_TOKEN": "gateway-token",
        "NEW_API_KEY": "new-secret",
    }
    assert captured["was_running"] is True
    assert captured["ensure_plugins"] is True
    assert secret_env_svc.get_secret_env_values(instance) == {"NEW_API_KEY": "new-secret"}


@pytest.mark.asyncio
async def test_update_openclaw_channel_settings_persists_feishu_config(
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
        generated = {
            "plugins": {
                "allow": ["soul-bridge"],
                "entries": {
                    "soul-bridge": {
                        "config": {
                            "bridge": {"token": instance.bridge_token},
                            "gateway": {"token": "gateway-token"},
                        }
                    }
                },
            }
        }
        effective = config_svc.apply_saved_channel_settings(generated, instance)
        return "generated", generated, None, effective

    async def fake_sync_effective_openclaw_config_to_remote(db, instance, config, **kwargs):
        return f"/opt/soulstore/instances/{instance.id}/config/openclaw.json", None

    async def fake_apply_runtime_config_if_running(db, instance, *, was_running, config=None):
        assert was_running is True
        assert config["channels"]["feishu"]["defaultAccount"] == config_svc.FEISHU_DEFAULT_ACCOUNT_ID
        assert config["channels"]["feishu"]["accounts"][config_svc.FEISHU_DEFAULT_ACCOUNT_ID]["appId"] == "cli-feishu"
        assert config["channels"]["feishu"]["dmPolicy"] == "allowlist"
        assert "feishu" in config["plugins"]["allow"]
        assert config["plugins"]["entries"]["feishu"]["enabled"] is True
        return True, "restart", None

    monkeypatch.setattr(deploy_service, "resolve_effective_openclaw_config", fake_resolve_effective_openclaw_config)
    monkeypatch.setattr(deploy_service, "sync_effective_openclaw_config_to_remote", fake_sync_effective_openclaw_config_to_remote)
    monkeypatch.setattr(deploy_service, "apply_runtime_config_if_running", fake_apply_runtime_config_if_running)

    payload = {
        "feishu": {
            "enabled": True,
            "app_id": "cli-feishu",
            "app_secret": "feishu-secret",
            "bot_name": "Feishu Bot",
            "domain": "lark",
            "connection_mode": "websocket",
            "verification_token": None,
            "encrypt_key": "encrypt-key",
            "dm_policy": "allowlist",
            "allow_from": ["ou_1"],
            "group_policy": "open",
            "group_allow_from": ["ou_2"],
        },
        "discord": {
            "enabled": False,
            "token": "",
            "dm_policy": "open",
            "allow_from": [],
            "group_mode": "open",
            "require_mention": True,
        },
        "dingtalk": {
            "enabled": False,
            "client_id": "",
            "client_secret": "",
            "session_timeout_ms": 1800000,
        },
    }
    resp = await client_with_auth.put(
        f"/api/v1/shells/openclaw/{instance_id}/channels",
        json=payload,
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["feishu"]["app_id"] == "cli-feishu"
    assert data["remote_synced"] is True
    assert data["runtime_applied"] is True

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        saved = ((reloaded.provision or {}).get("openclaw_settings") or {}).get("channels") or {}
        assert saved["feishu"]["app_id"] == "cli-feishu"
        assert saved["feishu"]["app_secret"] == "feishu-secret"
        assert saved["feishu"]["dm_policy"] == "allowlist"
        assert saved["feishu"]["group_policy"] == "open"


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

    async def fake_apply_runtime_config_if_running(db, instance, *, was_running, config=None):
        assert was_running is True
        assert config == {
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
                            "bridge": {"token": instance.bridge_token},
                            "gateway": {"token": "gateway-token"},
                        }
                    }
                }
            },
        }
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

    assert config["browser"] == {
        "enabled": True,
        "noSandbox": True,
        "headless": True,
    }


@pytest.mark.asyncio
async def test_create_openclaw_instance_persists_runtime_settings_into_generated_openclaw_config(
    client_with_auth: AsyncClient,
):
    suffix = str(uuid.uuid4())[:8]
    ecs_resp = await client_with_auth.post(
        "/api/v1/ecs",
        json={
            "name": f"runtime-settings-ecs-{suffix}",
            "provider": "aliyun",
            "ssh": {
                "host": "10.0.0.3",
                "port": 22,
                "username": "root",
                "auth_type": "password",
                "password": "test123",
            },
        },
    )
    assert ecs_resp.status_code in (200, 201), ecs_resp.text
    ecs_id = ecs_resp.json()["id"]

    resp = await client_with_auth.post(
        "/api/v1/shells/openclaw",
        json={
            "name": "runtime-settings-create",
            "ecs_id": ecs_id,
            "browser_enabled": False,
            "kimi_web_search_enabled": True,
        },
    )

    assert resp.status_code in (200, 201), resp.text
    payload = resp.json()
    assert payload["provision"]["openclaw_settings"]["agent_defaults"]["browser_enabled"] is False
    assert payload["provision"]["openclaw_settings"]["runtime"]["kimi_web_search_enabled"] is True

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(payload["id"])))
        ).scalar_one()
        assert reloaded.provision["openclaw_settings"]["agent_defaults"]["browser_enabled"] is False
        assert reloaded.provision["openclaw_settings"]["runtime"]["kimi_web_search_enabled"] is True

        config = deploy_service.generate_openclaw_config(
            reloaded,
            "ws://core.example/api/v1/bridge/ws",
            instance_models=None,
            web_search_config=deploy_service.org_web_search_svc.ResolvedOpenClawWebSearchConfig(
                provider="kimi",
                plugin_id="moonshot",
                api_env_name="MOONSHOT_API_KEY",
                api_key="platform-kimi-key",
                base_url="https://api.moonshot.cn/v1",
                model="moonshot-v1-128k",
                source="platform",
            ),
        )

    assert config["browser"]["enabled"] is False
    assert config["tools"]["web"]["search"] == {
        "enabled": True,
        "provider": "kimi",
    }
    assert "moonshot" in config["plugins"]["allow"]
    assert config["plugins"]["entries"]["moonshot"]["config"]["webSearch"] == {
        "apiKey": "${MOONSHOT_API_KEY}",
        "baseUrl": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-128k",
    }


@pytest.mark.asyncio
async def test_patch_kimi_web_search_enabled_persists_into_generated_openclaw_config(
    client_with_auth: AsyncClient,
):
    instance_id = await _create_openclaw_instance(client_with_auth)

    resp = await client_with_auth.patch(
        f"/api/v1/shells/openclaw/{instance_id}",
        json={"kimi_web_search_enabled": True},
    )

    assert resp.status_code == 200, resp.text
    assert resp.json()["provision"]["openclaw_settings"]["runtime"]["kimi_web_search_enabled"] is True

    async with async_session() as db:
        reloaded = (
            await db.execute(select(OpenClawInstance).where(OpenClawInstance.id == uuid.UUID(instance_id)))
        ).scalar_one()
        assert reloaded.provision["openclaw_settings"]["runtime"]["kimi_web_search_enabled"] is True

        config = deploy_service.generate_openclaw_config(
            reloaded,
            "ws://core.example/api/v1/bridge/ws",
            instance_models=None,
            web_search_config=deploy_service.org_web_search_svc.ResolvedOpenClawWebSearchConfig(
                provider="kimi",
                plugin_id="moonshot",
                api_env_name="MOONSHOT_API_KEY",
                api_key="platform-kimi-key",
                base_url="https://api.moonshot.cn/v1",
                model="moonshot-v1-128k",
                source="platform",
            ),
        )

    assert config["tools"]["web"]["search"] == {
        "enabled": True,
        "provider": "kimi",
    }
    assert "moonshot" in config["plugins"]["allow"]
    assert config["plugins"]["entries"]["moonshot"]["config"]["webSearch"] == {
        "apiKey": "${MOONSHOT_API_KEY}",
        "baseUrl": "https://api.moonshot.cn/v1",
        "model": "moonshot-v1-128k",
    }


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
