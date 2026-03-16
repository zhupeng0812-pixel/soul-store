from types import SimpleNamespace

from app.services import openclaw_config_service as svc
from app.utils.crypto import encrypt_credential


def make_instance(**kwargs):
    defaults = {
        "provision": {},
        "gateway_token": encrypt_credential("gateway-token"),
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def test_save_and_read_manual_config_mode():
    instance = make_instance()

    svc.save_manual_config(instance, "manual", {"gateway": {"port": 18789}})

    assert svc.get_config_mode(instance) == "manual"
    assert svc.get_manual_config(instance) == {"gateway": {"port": 18789}}

    svc.save_manual_config(instance, "generated", None)

    assert svc.get_config_mode(instance) == "generated"
    assert svc.get_manual_config(instance) is None


def test_apply_saved_channel_settings_builds_runtime_config():
    instance = make_instance()
    svc.save_channel_settings(
        instance,
        {
            "feishu": {
                "enabled": True,
                "app_id": "cli-feishu",
                "app_secret": "feishu-secret",
                "dm_policy": "allowlist",
                "allow_from": ["ou_1"],
                "group_policy": "allowlist",
                "group_allow_from": ["oc_group_1"],
            },
            "discord": {
                "enabled": True,
                "token": "discord-token",
                "dm_policy": "disabled",
                "group_mode": "open",
                "require_mention": False,
            },
            "dingtalk": {
                "enabled": True,
                "client_id": "ding-client",
                "client_secret": "ding-secret",
                "session_timeout_ms": 900000,
            },
        },
    )

    config = svc.apply_saved_channel_settings({"plugins": {"entries": {}}}, instance)

    assert config["channels"]["feishu"]["defaultAccount"] == svc.FEISHU_DEFAULT_ACCOUNT_ID
    assert config["channels"]["feishu"]["accounts"][svc.FEISHU_DEFAULT_ACCOUNT_ID]["appId"] == "cli-feishu"
    assert config["channels"]["feishu"]["dmPolicy"] == "allowlist"
    assert config["channels"]["feishu"]["allowFrom"] == ["ou_1"]
    assert config["channels"]["feishu"]["groupPolicy"] == "allowlist"
    assert config["channels"]["feishu"]["groupAllowFrom"] == ["oc_group_1"]
    assert config["channels"]["discord"]["guilds"]["*"]["requireMention"] is False
    assert config["channels"]["dingtalk-connector"]["gatewayToken"] == "gateway-token"
    assert set(config["plugins"]["allow"]) >= {svc.FEISHU_PLUGIN_ID, svc.DINGTALK_CONNECTOR_NAME}
    assert config["plugins"]["entries"][svc.FEISHU_PLUGIN_ID]["enabled"] is True
    assert svc.FEISHU_PLUGIN_ID not in config.get("plugins", {}).get("installs", {})
    assert config["plugins"]["entries"]["dingtalk-connector"]["enabled"] is True
    assert config["plugins"]["installs"]["dingtalk-connector"]["spec"] == svc.DINGTALK_CONNECTOR_SPEC


def test_apply_saved_channel_settings_backfills_allow_from_for_open_dm_policy():
    instance = make_instance()
    svc.save_channel_settings(
        instance,
        {
            "feishu": {
                "enabled": True,
                "app_id": "cli-feishu",
                "app_secret": "feishu-secret",
                "dm_policy": "open",
                "allow_from": [],
            },
        },
    )

    config = svc.apply_saved_channel_settings({}, instance)

    assert config["channels"]["feishu"]["allowFrom"] == ["*"]
