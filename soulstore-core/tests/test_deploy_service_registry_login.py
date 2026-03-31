import uuid
from types import SimpleNamespace

import pytest

from app.services import deploy_service


@pytest.mark.asyncio
async def test_ensure_registry_login_on_ecs_runs_docker_login_for_configured_acr(
    monkeypatch: pytest.MonkeyPatch,
):
    ecs_id = uuid.uuid4()
    commands: list[str] = []

    async def fake_execute_command(
        db,
        target_ecs_id,
        command,
        timeout=30,
        working_directory=None,
        **kwargs,
    ):
        assert target_ecs_id == ecs_id
        commands.append(command)
        return SimpleNamespace(exit_code=0, stdout="", stderr="")

    monkeypatch.setattr(
        "app.services.deploy_service.ssh_service.execute_command",
        fake_execute_command,
    )
    monkeypatch.setattr(
        "app.config.settings.acr_openclaw_registry_host",
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com",
    )
    monkeypatch.setattr(
        "app.config.settings.acr_openclaw_registry_username",
        "acr-user",
    )
    monkeypatch.setattr(
        "app.config.settings.acr_openclaw_registry_password",
        "acr-password",
    )

    await deploy_service._ensure_registry_login_on_ecs(
        None,
        ecs_id,
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com/soulstore-openclaw/openclaw-runtime-devtools:release-20260313-109a5c6",
    )

    assert len(commands) == 1
    assert "docker login" in commands[0]
    assert "acr-ciqtek-registry.cn-hangzhou.cr.aliyuncs.com" in commands[0]
    assert "--username acr-user --password-stdin" in commands[0]


@pytest.mark.asyncio
async def test_ensure_registry_login_on_ecs_skips_non_matching_registry(
    monkeypatch: pytest.MonkeyPatch,
):
    async def fake_execute_command(
        db,
        target_ecs_id,
        command,
        timeout=30,
        working_directory=None,
        **kwargs,
    ):
        raise AssertionError("docker login should not be executed")

    monkeypatch.setattr(
        "app.services.deploy_service.ssh_service.execute_command",
        fake_execute_command,
    )
    monkeypatch.setattr(
        "app.config.settings.acr_openclaw_registry_host",
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com",
    )
    monkeypatch.setattr(
        "app.config.settings.acr_openclaw_registry_username",
        "acr-user",
    )
    monkeypatch.setattr(
        "app.config.settings.acr_openclaw_registry_password",
        "acr-password",
    )

    await deploy_service._ensure_registry_login_on_ecs(
        None,
        uuid.uuid4(),
        "ghcr.io/openclaw/openclaw:latest",
    )


def test_extract_registry_host_handles_tag_and_digest_refs():
    assert (
        deploy_service._extract_registry_host(
            "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com/soulstore-openclaw/openclaw-runtime-browser:release-20260313-109a5c6"
        )
        == "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com"
    )
    assert (
        deploy_service._extract_registry_host(
            "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com/soulstore-openclaw/openclaw-runtime-browser@sha256:deadbeef"
        )
        == "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com"
    )
    assert deploy_service._extract_registry_host("openclaw/openclaw:latest") is None


def test_resolve_instance_image_ref_rewrites_managed_vpc_host_to_public(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "app.config.settings.acr_openclaw_registry_host",
        "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com",
    )

    instance = SimpleNamespace(
        image=SimpleNamespace(
            image_ref=(
                "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com/"
                "soulstore-openclaw/openclaw-runtime-browser:20260324-summarize-cli-f103129"
            )
        )
    )

    assert deploy_service._resolve_instance_image_ref(instance) == (
        "acr-ciqtek-registry.cn-hangzhou.cr.aliyuncs.com/"
        "soulstore-openclaw/openclaw-runtime-browser:20260324-summarize-cli-f103129"
    )


def test_resolve_instance_image_ref_keeps_public_host_when_configured_host_is_public(
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(
        "app.config.settings.acr_openclaw_registry_host",
        "acr-ciqtek-registry.cn-hangzhou.cr.aliyuncs.com",
    )

    instance = SimpleNamespace(
        image=SimpleNamespace(
            image_ref=(
                "acr-ciqtek-registry-vpc.cn-hangzhou.cr.aliyuncs.com/"
                "soulstore-openclaw/openclaw-runtime-browser:20260324-summarize-cli-f103129"
            )
        )
    )

    assert deploy_service._resolve_instance_image_ref(instance) == (
        "acr-ciqtek-registry.cn-hangzhou.cr.aliyuncs.com/"
        "soulstore-openclaw/openclaw-runtime-browser:20260324-summarize-cli-f103129"
    )
