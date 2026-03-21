from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.api import model_providers, models, playground
from app.services.deploy_service import generate_compose, generate_openclaw_config
from app.utils.crypto import encrypt_credential
from app.utils.model_names import (
    build_model_full_name,
    derive_instance_runtime_model_refs,
    derive_openclaw_model_ref,
    resolve_instance_runtime_model_name,
)


def test_build_model_full_name_avoids_duplicate_provider_prefix():
    assert build_model_full_name("google", "google/gemini-3-flash-preview") == (
        "google/gemini-3-flash-preview"
    )
    assert build_model_full_name(
        "google/gemini-3-flash-preview",
        "google/gemini-3-flash-preview",
    ) == "google/gemini-3-flash-preview"


def test_api_model_responses_use_deduplicated_full_name():
    now = datetime.now(timezone.utc)
    provider = SimpleNamespace(
        id=uuid4(),
        name="google/gemini-3-flash-preview",
        display_name="Google",
    )
    model = SimpleNamespace(
        id=uuid4(),
        provider_id=provider.id,
        provider=provider,
        model_id="google/gemini-3-flash-preview",
        display_name="Gemini 3 Flash Preview",
        description=None,
        reasoning=False,
        input_modalities=["text"],
        output_modalities=["text"],
        context_window=None,
        max_tokens=None,
        cost_input=None,
        cost_output=None,
        cost_cache_read=None,
        cost_cache_write=None,
        enabled=True,
        sort_order=0,
        config={},
        created_at=now,
        updated_at=now,
    )

    assert models._model_to_response(model).full_name == "google/gemini-3-flash-preview"
    assert (
        model_providers._model_to_response(model).full_name == "google/gemini-3-flash-preview"
    )
    assert playground._model_to_response(model).full_name == "google/gemini-3-flash-preview"


def test_derive_openclaw_model_ref_normalizes_prefixed_model_ids():
    ref = derive_openclaw_model_ref(
        "google/gemini-3-flash-preview",
        "google/gemini-3-flash-preview",
        provider_is_builtin=True,
    )
    assert ref.provider_key == "google"
    assert ref.model_id == "gemini-3-flash-preview"
    assert ref.full_name == "google/gemini-3-flash-preview"


def test_generate_openclaw_config_uses_normalized_model_reference():
    provider = SimpleNamespace(
        id=uuid4(),
        name="google/gemini-3-flash-preview",
        display_name="Google",
        api_type="openai-completions",
        base_url="http://34.31.221.154:8195/v1",
        api_key_encrypted=None,
        is_builtin=False,
    )
    model = SimpleNamespace(
        provider=provider,
        model_id="google/gemini-3-flash-preview",
        display_name="Gemini 3 Flash Preview",
        reasoning=False,
        input_modalities=["text"],
        context_window=None,
        max_tokens=None,
        cost_input=None,
        cost_output=None,
        cost_cache_read=None,
        cost_cache_write=None,
    )
    instance_model = SimpleNamespace(model=model, is_default=True, api_key_encrypted=None)
    instance = SimpleNamespace(
        id=uuid4(),
        soul_id=None,
        bridge_token="bridge-token",
        gateway_token=None,
        api_key_encrypted=None,
        model_provider=None,
        model_name=None,
        llm_access_mode="direct",
        endpoints={},
        provision={},
    )

    config = generate_openclaw_config(instance, "ws://119.45.132.93:8000/api/v1/bridge/ws", [instance_model])

    assert config["agents"]["defaults"]["model"]["primary"] == "google/gemini-3-flash-preview"
    assert config["models"]["providers"]["google"]["api"] == "openai-completions"
    assert config["models"]["providers"]["google"]["baseUrl"] == "http://34.31.221.154:8195/v1"
    assert config["models"]["providers"]["google"]["models"] == [
        {"id": "gemini-3-flash-preview", "name": "Gemini 3 Flash Preview", "input": ["text"]}
    ]


def test_generate_openclaw_config_exports_builtin_env_for_prefixed_google_provider():
    provider = SimpleNamespace(
        id=uuid4(),
        name="google/gemini-3-flash-preview",
        display_name="Google",
        api_type="openai-completions",
        base_url="http://34.31.221.154:8195/v1",
        api_key_encrypted=encrypt_credential("google-secret"),
        is_builtin=False,
    )
    model = SimpleNamespace(
        provider=provider,
        model_id="google/gemini-3-flash-preview",
        display_name="Gemini 3 Flash Preview",
        reasoning=False,
        input_modalities=["text"],
        context_window=None,
        max_tokens=None,
        cost_input=None,
        cost_output=None,
        cost_cache_read=None,
        cost_cache_write=None,
    )
    instance_model = SimpleNamespace(model=model, is_default=True, api_key_encrypted=None)
    instance = SimpleNamespace(
        id=uuid4(),
        soul_id=None,
        bridge_token="bridge-token",
        gateway_token=None,
        api_key_encrypted=None,
        model_provider=None,
        model_name=None,
        llm_access_mode="direct",
        endpoints={},
        provision={},
    )

    config = generate_openclaw_config(
        instance,
        "ws://119.45.132.93:8000/api/v1/bridge/ws",
        [instance_model],
    )

    # env 段不再写入 openclaw.json（SEC-013: 由 Docker env_file 注入）
    assert "env" not in config


def test_generate_openclaw_config_exports_builtin_provider_api_keys_to_env():
    provider = SimpleNamespace(
        id=uuid4(),
        name="anthropic",
        display_name="Anthropic",
        api_type="anthropic-messages",
        base_url="https://api.anthropic.com",
        api_key_encrypted=encrypt_credential("anthropic-secret"),
        is_builtin=True,
    )
    model = SimpleNamespace(
        provider=provider,
        model_id="claude-sonnet-4-20250514",
        display_name="Claude Sonnet 4",
        reasoning=False,
        input_modalities=["text"],
        context_window=None,
        max_tokens=None,
        cost_input=None,
        cost_output=None,
        cost_cache_read=None,
        cost_cache_write=None,
    )
    instance_model = SimpleNamespace(model=model, is_default=True, api_key_encrypted=None)
    instance = SimpleNamespace(
        id=uuid4(),
        soul_id=None,
        bridge_token="bridge-token",
        gateway_token=None,
        api_key_encrypted=None,
        model_provider=None,
        model_name=None,
        llm_access_mode="direct",
        endpoints={},
        provision={},
    )

    config = generate_openclaw_config(
        instance,
        "ws://119.45.132.93:8000/api/v1/bridge/ws",
        [instance_model],
    )

    assert config["agents"]["defaults"]["model"]["primary"] == "anthropic/claude-sonnet-4-20250514"
    # env 段不再写入 openclaw.json（SEC-013: 由 Docker env_file 注入）
    assert "env" not in config


def test_instance_runtime_model_refs_keep_builtin_and_custom_google_distinct():
    builtin_provider = SimpleNamespace(
        id=uuid4(),
        name="google",
        is_builtin=True,
    )
    custom_provider = SimpleNamespace(
        id=uuid4(),
        name="google/gemini-3-flash-preview",
        is_builtin=False,
    )
    builtin_model = SimpleNamespace(
        provider=builtin_provider,
        model_id="gemini-3-flash-preview",
    )
    custom_model = SimpleNamespace(
        provider=custom_provider,
        model_id="google/gemini-3-flash-preview",
    )
    bindings = [
        SimpleNamespace(id=uuid4(), model=builtin_model),
        SimpleNamespace(id=uuid4(), model=custom_model),
    ]

    refs = derive_instance_runtime_model_refs(bindings)

    assert [ref.full_name for ref in refs] == [
        "google/gemini-3-flash-preview",
        "google-2/gemini-3-flash-preview",
    ]


def test_instance_runtime_model_refs_prefer_gateway_published_name():
    provider = SimpleNamespace(
        id=uuid4(),
        name="deepseek",
        is_builtin=False,
    )
    model = SimpleNamespace(
        provider=provider,
        model_id="deepseek-chat",
    )
    bindings = [
        SimpleNamespace(
            id=uuid4(),
            model=model,
            config={"gateway_published_name": "gateway/chat-default"},
        )
    ]

    refs = derive_instance_runtime_model_refs(bindings, llm_access_mode="gateway")

    assert len(refs) == 1
    assert refs[0].provider_alias == "platform"
    assert refs[0].model_id == "gateway/chat-default"
    assert refs[0].full_name == "platform/gateway/chat-default"


def test_instance_runtime_model_refs_ignore_gateway_published_name_in_direct_mode():
    provider = SimpleNamespace(
        id=uuid4(),
        name="deepseek",
        is_builtin=False,
    )
    model = SimpleNamespace(
        provider=provider,
        model_id="deepseek-chat",
    )
    binding = SimpleNamespace(
        id=uuid4(),
        model=model,
        config={"gateway_published_name": "gateway/chat-default"},
    )

    refs = derive_instance_runtime_model_refs([binding], llm_access_mode="direct")

    assert len(refs) == 1
    assert refs[0].provider_alias == "deepseek"
    assert refs[0].model_id == "deepseek-chat"
    assert refs[0].full_name == "deepseek/deepseek-chat"


def test_instance_runtime_model_refs_defaults_to_direct_mode_when_not_set():
    provider = SimpleNamespace(
        id=uuid4(),
        name="deepseek",
        is_builtin=False,
    )
    model = SimpleNamespace(
        provider=provider,
        model_id="deepseek-chat",
    )

    refs = derive_instance_runtime_model_refs(
        [SimpleNamespace(id=uuid4(), model=model)]
    )

    assert len(refs) == 1
    assert refs[0].provider_alias == "deepseek"
    assert refs[0].model_id == "deepseek-chat"
    assert refs[0].full_name == "deepseek/deepseek-chat"


def test_resolve_instance_runtime_model_name_normalizes_gateway_aliases():
    provider = SimpleNamespace(
        id=uuid4(),
        name="zai",
        is_builtin=False,
    )
    model = SimpleNamespace(
        provider=provider,
        model_id="glm-5-turbo",
    )
    binding = SimpleNamespace(
        id=uuid4(),
        model=model,
        config={"gateway_published_name": "zai/glm-5-turbo"},
    )

    assert (
        resolve_instance_runtime_model_name(
            "platform/zai/glm-5-turbo",
            [binding],
            llm_access_mode="gateway",
        )
        == "platform/zai/glm-5-turbo"
    )
    assert (
        resolve_instance_runtime_model_name(
            "zai/glm-5-turbo",
            [binding],
            llm_access_mode="gateway",
        )
        == "platform/zai/glm-5-turbo"
    )
    assert (
        resolve_instance_runtime_model_name(
            "glm-5-turbo",
            [binding],
            llm_access_mode="gateway",
        )
        == "platform/zai/glm-5-turbo"
    )


def test_resolve_instance_runtime_model_name_ambiguous_short_alias_returns_none():
    provider_one = SimpleNamespace(
        id=uuid4(),
        name="openai",
        is_builtin=False,
    )
    provider_two = SimpleNamespace(
        id=uuid4(),
        name="azure",
        is_builtin=False,
    )
    model_one = SimpleNamespace(
        provider=provider_one,
        model_id="gpt-4o",
    )
    model_two = SimpleNamespace(
        provider=provider_two,
        model_id="gpt-4o",
    )
    bindings = [
        SimpleNamespace(id=uuid4(), model=model_one),
        SimpleNamespace(id=uuid4(), model=model_two),
    ]

    assert (
        resolve_instance_runtime_model_name(
            "gpt-4o",
            bindings,
            llm_access_mode="direct",
        )
        is None
    )
    assert (
        resolve_instance_runtime_model_name(
            "openai/gpt-4o",
            bindings,
            llm_access_mode="direct",
        )
        == "openai/gpt-4o"
    )
    assert (
        resolve_instance_runtime_model_name(
            "azure/gpt-4o",
            bindings,
            llm_access_mode="direct",
        )
        == "azure/gpt-4o"
    )


def test_instance_runtime_model_refs_avoid_duplicate_provider_and_model_name():
    binding = _make_model_binding("step-3.5-flash", "step-3.5-flash")

    refs = derive_instance_runtime_model_refs([binding])

    assert len(refs) == 1
    assert refs[0].provider_alias == "step-3.5-flash"
    assert refs[0].model_id == "step-3.5-flash"
    assert refs[0].full_name == "step-3.5-flash"


def test_generate_openclaw_config_gateway_mode_uses_single_platform_provider():
    instance = _make_instance(
        llm_access_mode="gateway",
        owner_id=uuid4(),
        org_id=uuid4(),
    )
    default = SimpleNamespace(
        model=_make_model_binding("deepseek", "deepseek-chat", is_default=True).model,
        is_default=True,
        api_key_encrypted=None,
        config={"gateway_published_name": "deepseek/deepseek-chat"},
    )
    fallback = SimpleNamespace(
        model=_make_model_binding("vertex", "google/gemini-3.1-flash-lite-preview").model,
        is_default=False,
        api_key_encrypted=None,
        config={"gateway_published_name": "vertex/google/gemini-3.1-flash-lite-preview"},
    )

    config = generate_openclaw_config(
        instance,
        "ws://core.example/api/v1/bridge/ws",
        [default, fallback],
        llm_client_key_secret="slk-platform-key",
    )

    providers = config["models"]["providers"]
    assert list(providers.keys()) == ["platform"]
    assert providers["platform"]["apiKey"] == "slk-platform-key"
    assert providers["platform"]["baseUrl"] == "ws://core.example/api/v1/llm-gateway/v1".replace("ws://", "http://")
    assert providers["platform"]["api"] == "openai-completions"
    assert providers["platform"]["headers"]["X-SoulStore-Source-Type"] == "openclaw"
    assert providers["platform"]["models"] == [
        {"id": "deepseek/deepseek-chat", "name": "deepseek/deepseek-chat", "input": ["text"]},
        {
            "id": "vertex/google/gemini-3.1-flash-lite-preview",
            "name": "vertex/google/gemini-3.1-flash-lite-preview",
            "input": ["text"],
        },
    ]
    assert config["agents"]["defaults"]["model"]["primary"] == "platform/deepseek/deepseek-chat"
    assert config["agents"]["defaults"]["model"]["fallbacks"] == [
        "platform/vertex/google/gemini-3.1-flash-lite-preview"
    ]


def test_generate_compose_uses_env_file_not_inline_env():
    instance_id = uuid4()
    ecs_id = uuid4()
    inst = SimpleNamespace(
        id=instance_id,
        gateway_token=encrypt_credential("gateway-token"),
        api_key_encrypted=None,
        model_provider=None,
        image=SimpleNamespace(image_ref="ghcr.io/openclaw/openclaw:latest"),
        soul_id=None,
        soul_agent_token=None,
        soul_agent_container_name=f"soul-agent-{str(instance_id).replace('-', '')[:12]}",
        openclaw_config={},
    )

    compose = generate_compose([inst], ecs_id)

    # compose 通过 env_file 加载 runtime.env，不内联明文 secrets
    assert f"{instance_id}/runtime.env" in compose
    assert "GEMINI_API_KEY" not in compose


def test_generate_compose_includes_runtime_platform_when_provided():
    instance_id = uuid4()
    ecs_id = uuid4()
    inst = SimpleNamespace(
        id=instance_id,
        gateway_token=encrypt_credential("gateway-token"),
        api_key_encrypted=None,
        model_provider=None,
        image=SimpleNamespace(image_ref="ghcr.io/openclaw/openclaw:latest"),
        soul_id=None,
        soul_agent_token=None,
        soul_agent_container_name=f"soul-agent-{str(instance_id).replace('-', '')[:12]}",
        openclaw_config={},
    )

    compose = generate_compose([inst], ecs_id, runtime_platform="linux/amd64")

    assert "platform: linux/amd64" in compose


# ── SEC-013: openclaw.json 配置加固测试 ──


def _make_instance(**overrides):
    defaults = dict(
        id=uuid4(),
        soul_id=None,
        bridge_token="bridge-token",
        gateway_token=None,
        api_key_encrypted=None,
        model_provider=None,
        model_name=None,
        llm_access_mode="direct",
        endpoints={},
        provision={},
    )
    defaults.update(overrides)
    return SimpleNamespace(**defaults)


def _make_model_binding(provider_name, model_id, *, is_default=False, is_builtin=False):
    provider = SimpleNamespace(
        id=uuid4(),
        name=provider_name,
        display_name=provider_name.title(),
        api_type="openai-completions",
        base_url=f"https://api.{provider_name}.com/v1",
        api_key_encrypted=encrypt_credential(f"{provider_name}-secret"),
        is_builtin=is_builtin,
    )
    model = SimpleNamespace(
        provider=provider,
        model_id=model_id,
        display_name=model_id,
        reasoning=False,
        input_modalities=["text"],
        context_window=None,
        max_tokens=None,
        cost_input=None,
        cost_output=None,
        cost_cache_read=None,
        cost_cache_write=None,
    )
    return SimpleNamespace(model=model, is_default=is_default, api_key_encrypted=None)


def _gen(instance=None, instance_models=None):
    inst = instance or _make_instance()
    return generate_openclaw_config(inst, "ws://localhost:8000/api/v1/bridge/ws", instance_models)


class TestSec013ConfigHardening:
    """SEC-013: openclaw.json 配置加固"""

    def test_plugins_allow_always_includes_soul_bridge(self):
        config = _gen()
        assert "soul-bridge" in config["plugins"]["allow"]

    def test_no_env_section_in_config(self):
        im = _make_model_binding("deepseek", "deepseek-chat", is_default=True)
        config = _gen(instance_models=[im])
        assert "env" not in config

    def test_model_fallbacks_from_non_default_models(self):
        default = _make_model_binding("deepseek", "deepseek-chat", is_default=True)
        fallback1 = _make_model_binding("step", "step-3.5-flash")
        fallback2 = _make_model_binding("openai", "gpt-4o", is_builtin=True)
        config = _gen(instance_models=[default, fallback1, fallback2])

        model_cfg = config["agents"]["defaults"]["model"]
        assert model_cfg["primary"] == "deepseek/deepseek-chat"
        assert "fallbacks" in model_cfg
        assert len(model_cfg["fallbacks"]) == 2
        assert "step/step-3.5-flash" in model_cfg["fallbacks"]

    def test_no_fallbacks_when_single_model(self):
        default = _make_model_binding("deepseek", "deepseek-chat", is_default=True)
        config = _gen(instance_models=[default])
        assert "fallbacks" not in config["agents"]["defaults"]["model"]

    def test_sandbox_mode_off(self):
        config = _gen()
        assert config["agents"]["defaults"]["sandbox"] == {"mode": "off"}

    def test_timeout_seconds(self):
        config = _gen()
        assert config["agents"]["defaults"]["timeoutSeconds"] == 300

    def test_loop_detection_enabled(self):
        config = _gen()
        assert config["tools"]["loopDetection"]["enabled"] is True

    def test_session_idle_reset_and_maintenance(self):
        config = _gen()
        assert config["session"]["reset"]["mode"] == "idle"
        assert config["session"]["reset"]["idleMinutes"] == 120
        assert config["session"]["maintenance"]["mode"] == "enforce"
        assert config["session"]["maintenance"]["pruneAfter"] == "7d"

    def test_browser_disabled_by_default(self):
        config = _gen()
        assert config["browser"] == {
            "enabled": False,
            "noSandbox": True,
            "headless": True,
        }

    def test_browser_enabled_from_provision(self):
        inst = _make_instance(provision={
            "openclaw_settings": {
                "agent_defaults": {"browser_enabled": True}
            }
        })
        config = _gen(instance=inst)
        assert config["browser"] == {
            "enabled": True,
            "noSandbox": True,
            "headless": True,
        }

    def test_control_ui_disabled(self):
        config = _gen()
        assert config["gateway"]["controlUi"]["enabled"] is False
