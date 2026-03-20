import uuid
from types import SimpleNamespace

import pytest

from app.schemas.shell import OpenClawInstanceUpdate
from app.services import openclaw_config_service as config_svc
from app.services import openclaw_service


class _FakeDB:
    async def flush(self):
        return None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "updater_name",
    ["patch_openclaw_instance", "update_openclaw_instance"],
)
async def test_soul_rebind_marks_instance_for_workspace_overwrite(
    updater_name: str,
):
    old_soul_id = uuid.uuid4()
    new_soul_id = uuid.uuid4()
    instance = SimpleNamespace(
        soul_id=old_soul_id,
        deploy_status="online",
        provision={},
        soul_agent_token="encrypted-token",
        llm_client_key_id=None,
        owner_id=None,
        endpoints={},
    )
    updater = getattr(openclaw_service, updater_name)

    await updater(
        _FakeDB(),
        instance,
        OpenClawInstanceUpdate(soul_id=new_soul_id),
    )

    assert instance.soul_id == new_soul_id
    assert instance.deploy_status == "needs_redeploy"
    assert config_svc.should_force_workspace_soul_overwrite(instance) is True
    assert instance.soul_agent_token == "encrypted-token"


@pytest.mark.asyncio
async def test_patch_openclaw_instance_unbind_clears_token_and_overwrite_marker():
    old_soul_id = uuid.uuid4()
    instance = SimpleNamespace(
        soul_id=old_soul_id,
        deploy_status="online",
        provision={},
        soul_agent_token="encrypted-token",
        llm_client_key_id=None,
        owner_id=None,
        endpoints={},
    )
    config_svc.mark_workspace_soul_rebind_pending(instance)

    await openclaw_service.patch_openclaw_instance(
        _FakeDB(),
        instance,
        OpenClawInstanceUpdate.model_validate({"soul_id": None}),
    )

    assert instance.soul_id is None
    assert instance.deploy_status == "needs_redeploy"
    assert instance.soul_agent_token is None
    assert config_svc.should_force_workspace_soul_overwrite(instance) is False
