from types import SimpleNamespace
from uuid import uuid4

from app.utils.openclaw_runtime_models import build_openclaw_runtime_model_catalog


def _binding(
    *,
    provider_name: str,
    provider_display_name: str,
    model_id: str,
    display_name: str,
    gateway_published_name: str,
    is_default: bool = False,
):
    provider = SimpleNamespace(
        id=uuid4(),
        name=provider_name,
        display_name=provider_display_name,
    )
    model = SimpleNamespace(
        id=uuid4(),
        provider=provider,
        model_id=model_id,
        display_name=display_name,
    )
    return SimpleNamespace(
        id=uuid4(),
        model=model,
        is_default=is_default,
        config={"gateway_published_name": gateway_published_name},
        sort_order=0,
    )


def test_runtime_model_catalog_uses_effective_manual_models_over_bindings():
    bindings = [
        _binding(
            provider_name="dashscope",
            provider_display_name="DashScope",
            model_id="qwen3.5-flash",
            display_name="Qwen 3.5 Flash",
            gateway_published_name="dashscope/qwen3.5-flash",
        ),
        _binding(
            provider_name="openrouter",
            provider_display_name="OpenRouter",
            model_id="z-ai/glm-5-turbo",
            display_name="GLM 5 Turbo",
            gateway_published_name="openrouter/z-ai/glm-5-turbo",
        ),
    ]
    effective_config = {
        "agents": {
            "defaults": {
                "model": {
                    "primary": "platform/dashscope/qwen3.5-flash",
                }
            }
        },
        "models": {
            "providers": {
                "platform": {
                    "models": [
                        {
                            "id": "dashscope/qwen3.5-flash",
                            "name": "dashscope/qwen3.5-flash",
                            "input": ["text", "image"],
                        }
                    ]
                }
            }
        },
    }

    catalog = build_openclaw_runtime_model_catalog(effective_config, instance_models=bindings)

    assert catalog["primary_model_full_name"] == "platform/dashscope/qwen3.5-flash"
    assert [item["full_name"] for item in catalog["models"]] == [
        "platform/dashscope/qwen3.5-flash"
    ]
    assert catalog["models"][0]["provider_display_name"] == "DashScope"
    assert catalog["models"][0]["display_name"] == "Qwen 3.5 Flash"


def test_runtime_model_catalog_preserves_gateway_published_openrouter_models():
    bindings = [
        _binding(
            provider_name="openrouter",
            provider_display_name="OpenRouter",
            model_id="xiaomi/mimo-v2-pro",
            display_name="Mimo V2 Pro",
            gateway_published_name="openrouter/xiaomi/mimo-v2-pro",
            is_default=True,
        ),
        _binding(
            provider_name="openrouter",
            provider_display_name="OpenRouter",
            model_id="z-ai/glm-5-turbo",
            display_name="GLM 5 Turbo",
            gateway_published_name="openrouter/z-ai/glm-5-turbo",
        ),
    ]
    effective_config = {
        "agents": {
            "defaults": {
                "model": {
                    "primary": "platform/openrouter/xiaomi/mimo-v2-pro",
                    "fallbacks": ["platform/openrouter/z-ai/glm-5-turbo"],
                }
            }
        },
        "models": {
            "providers": {
                "platform": {
                    "models": [
                        {"id": "openrouter/xiaomi/mimo-v2-pro", "name": "openrouter/xiaomi/mimo-v2-pro"},
                        {"id": "openrouter/z-ai/glm-5-turbo", "name": "openrouter/z-ai/glm-5-turbo"},
                    ]
                }
            }
        },
    }

    catalog = build_openclaw_runtime_model_catalog(effective_config, instance_models=bindings)

    assert catalog["primary_model_full_name"] == "platform/openrouter/xiaomi/mimo-v2-pro"
    assert [item["full_name"] for item in catalog["models"]] == [
        "platform/openrouter/xiaomi/mimo-v2-pro",
        "platform/openrouter/z-ai/glm-5-turbo",
    ]
    assert catalog["models"][0]["display_name"] == "Mimo V2 Pro"
    assert catalog["models"][1]["display_name"] == "GLM 5 Turbo"
    assert catalog["models"][1]["config"]["gateway_published_name"] == "openrouter/z-ai/glm-5-turbo"
