from types import SimpleNamespace

from app.services import deploy_service
from app.services import openclaw_secret_env_service as svc
from app.utils.crypto import encrypt_credential


def make_instance(**kwargs):
    defaults = {
        "provision": {},
        "gateway_token": None,
        "bridge_token": None,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_save_secret_env_values_encrypts_and_migrates_legacy_plaintext():
    instance = make_instance(
        provision={
            "openclaw_settings": {
                "manual_secret_env": {
                    "LEGACY_API_KEY": "legacy-secret",
                }
            }
        }
    )

    saved = svc.save_secret_env_values(
        instance,
        {
            "NEW_API_KEY": "new-secret",
        },
    )

    assert saved == {
        "LEGACY_API_KEY": "legacy-secret",
        "NEW_API_KEY": "new-secret",
    }
    assert svc.get_secret_env_values(instance) == {
        "LEGACY_API_KEY": "legacy-secret",
        "NEW_API_KEY": "new-secret",
    }

    settings = instance.provision["openclaw_settings"]
    assert "manual_secret_env" not in settings
    assert settings["secret_env"]["NEW_API_KEY"] != "new-secret"
    assert settings["secret_env"]["LEGACY_API_KEY"] != "legacy-secret"


def test_secret_env_state_masks_values_and_supports_clears():
    instance = make_instance()

    svc.replace_secret_env_values(
        instance,
        {
            "ALPHA": "one",
            "BETA": "two",
        },
    )
    svc.save_secret_env_values(
        instance,
        {"ALPHA": "updated"},
        clear_keys=["BETA"],
    )

    assert svc.get_secret_env_values(instance) == {"ALPHA": "updated"}

    state = svc.build_secret_env_state(instance, requested_keys=["ALPHA", "BETA", "MISSING"])
    assert state == [
        {
            "key": "ALPHA",
            "has_value": True,
            "masked": svc.MASKED_VALUE,
            "source": svc.SOURCE_INSTANCE,
        },
        {
            "key": "BETA",
            "has_value": False,
            "masked": "",
            "source": svc.SOURCE_INSTANCE,
        },
        {
            "key": "MISSING",
            "has_value": False,
            "masked": "",
            "source": svc.SOURCE_INSTANCE,
        },
    ]


def test_manual_secret_env_sync_clears_removed_keys_and_runtime_env_excludes_them():
    instance = make_instance()

    svc.replace_secret_env_values(
        instance,
        {
            "ALPHA": "alpha-secret",
            "BETA": "beta-secret",
        },
    )

    manual_config = {
        "models": {
            "providers": {
                "alpha": {"apiKey": "${ALPHA}"},
            }
        }
    }

    manual_env = deploy_service.update_manual_secret_env(instance, manual_config, {})

    assert manual_env == {"ALPHA": "alpha-secret"}
    assert svc.get_secret_env_values(instance) == {"ALPHA": "alpha-secret"}

    runtime_config, runtime_env = deploy_service._build_runtime_config_artifacts(
        instance,
        manual_config,
        "manual",
    )

    assert runtime_config == manual_config
    assert runtime_env == {"ALPHA": "alpha-secret"}
    assert "BETA" not in runtime_env


def test_build_runtime_config_artifacts_merges_secret_env_into_runtime_env():
    instance = make_instance(
        gateway_token=encrypt_credential("gateway-token"),
    )
    svc.replace_secret_env_values(
        instance,
        {
            "STEP_3_5_FLASH_API_KEY": "step-secret",
            "VERTEX_API_KEY": "vertex-secret",
        },
    )

    runtime_config, runtime_env = deploy_service._build_runtime_config_artifacts(
        instance,
        {"models": {"providers": {}}},
        "generated",
    )

    assert runtime_config == {"models": {"providers": {}}}
    assert runtime_env["OPENCLAW_GATEWAY_TOKEN"] == "gateway-token"
    assert runtime_env["STEP_3_5_FLASH_API_KEY"] == "step-secret"
    assert runtime_env["VERTEX_API_KEY"] == "vertex-secret"
