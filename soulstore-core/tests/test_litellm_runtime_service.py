import uuid

from app.models.model_provider import Model, ModelProvider
from app.services import litellm_runtime_service as runtime_svc
from app.services import llm_model_route_service as route_svc


def _make_target(*, runtime_overrides: dict | None = None) -> runtime_svc.LiteLLMTarget:
    provider = ModelProvider(
        id=uuid.uuid4(),
        name="vertex",
        display_name="Vertex",
        api_type="openai-completions",
        base_url="https://example.com/v1",
        enabled=True,
        config={},
    )
    model = Model(
        id=uuid.uuid4(),
        provider_id=provider.id,
        model_id="google/gemini-3.1-flash-lite-preview",
        display_name="Gemini Flash Lite",
        input_modalities=["text"],
        output_modalities=["text"],
        config={},
    )
    route = route_svc.ResolvedLLMRoute(
        route_id=uuid.uuid4(),
        published_name="vertex/google/gemini-3.1-flash-lite-preview",
        litellm_model="vertex/google/gemini-3.1-flash-lite-preview",
        provider_id=provider.id,
        provider_name=provider.name,
        model_id=model.id,
        model_name=model.display_name,
        source="route",
        config={},
    )
    return runtime_svc.LiteLLMTarget(
        provider=provider,
        model=model,
        route=route,
        model_name=model.model_id,
        litellm_model=route.litellm_model,
        api_key="test-key",
        runtime_overrides=runtime_overrides or {},
    )


def test_build_chat_kwargs_defaults_drop_params_on():
    target = _make_target()

    kwargs = runtime_svc._build_chat_kwargs(
        target,
        {
            "model": "vertex/google/gemini-3.1-flash-lite-preview",
            "messages": [{"role": "user", "content": "hello"}],
            "reasoning_effort": "low",
        },
        "req-1",
        stream=False,
    )

    assert kwargs["drop_params"] is True
    assert kwargs["reasoning_effort"] == "low"


def test_build_chat_kwargs_respects_explicit_drop_params_override():
    target = _make_target(runtime_overrides={"drop_params": False})

    kwargs = runtime_svc._build_chat_kwargs(
        target,
        {
            "model": "vertex/google/gemini-3.1-flash-lite-preview",
            "messages": [{"role": "user", "content": "hello"}],
        },
        "req-2",
        stream=False,
    )

    assert kwargs["drop_params"] is False
