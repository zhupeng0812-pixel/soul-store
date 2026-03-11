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
        endpoints={},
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
        endpoints={},
    )

    config = generate_openclaw_config(
        instance,
        "ws://119.45.132.93:8000/api/v1/bridge/ws",
        [instance_model],
    )

    assert config["env"] == {"GEMINI_API_KEY": "google-secret"}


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
        endpoints={},
    )

    config = generate_openclaw_config(
        instance,
        "ws://119.45.132.93:8000/api/v1/bridge/ws",
        [instance_model],
    )

    assert config["agents"]["defaults"]["model"]["primary"] == "anthropic/claude-sonnet-4-20250514"
    assert config["env"] == {"ANTHROPIC_API_KEY": "anthropic-secret"}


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


def test_generate_compose_includes_openclaw_config_env_vars():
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
        openclaw_config={"env": {"GEMINI_API_KEY": "google-secret"}},
    )

    compose = generate_compose([inst], ecs_id)

    assert "GEMINI_API_KEY: google-secret" in compose
