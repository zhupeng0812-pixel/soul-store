import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy import select

from app.db.database import async_session
from app.models.llm_gateway import LLMGatewayRequest
from app.models.token_usage import TokenUsage
from app.models.user import User
from app.services import llm_client_key_service as key_svc


class _FakeResponse:
    def __init__(self, body: dict, status_code: int = 200):
        self._body = body
        self.status_code = status_code
        self.headers = {
            "content-type": "application/json",
            "x-request-id": "litellm-test-request",
        }
        self.content = b'{"ok":true}'
        self.text = self.content.decode("utf-8")

    def json(self):
        return self._body


class _FakeAsyncClient:
    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, tb):
        return None

    async def post(self, url, json, headers):
        return _FakeResponse(
            {
                "id": "chatcmpl_test",
                "object": "chat.completion",
                "choices": [
                    {
                        "index": 0,
                        "message": {"role": "assistant", "content": "ok"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 5,
                    "completion_tokens": 7,
                    "total_tokens": 12,
                },
            }
        )


@pytest.mark.asyncio
async def test_llm_access_info_creates_default_key(client_with_auth: AsyncClient):
    response = await client_with_auth.get("/api/v1/llm-client-keys/access-info")
    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["base_url"].endswith("/api/v1/llm-gateway/v1")
    assert payload["default_key_prefix"].startswith("slk_")
    assert "/v1/chat/completions" in payload["supported_endpoints"]

    keys_response = await client_with_auth.get("/api/v1/llm-client-keys")
    assert keys_response.status_code == 200, keys_response.text
    keys = keys_response.json()
    assert any(item["is_default"] for item in keys)


@pytest.mark.asyncio
async def test_llm_gateway_chat_records_request_and_usage(
    client: AsyncClient,
    client_with_auth: AsyncClient,
    monkeypatch: pytest.MonkeyPatch,
):
    create_key_response = await client_with_auth.post(
        "/api/v1/llm-client-keys",
        json={"name": f"SDK {uuid.uuid4().hex[:6]}"},
    )
    assert create_key_response.status_code == 201, create_key_response.text
    llm_key = create_key_response.json()["key"]

    models_response = await client_with_auth.get("/api/v1/models")
    assert models_response.status_code == 200, models_response.text
    model_item = models_response.json()[0]
    published_model = f"sec014-test-{uuid.uuid4().hex[:6]}"
    route_response = await client_with_auth.post(
        "/api/v1/llm-model-routes",
        json={
            "model_id": model_item["id"],
            "published_name": published_model,
            "litellm_model": model_item["full_name"],
        },
    )
    assert route_response.status_code == 201, route_response.text

    from app.api import llm_gateway as llm_gateway_api

    monkeypatch.setattr(llm_gateway_api.httpx, "AsyncClient", _FakeAsyncClient)

    gateway_response = await client.post(
        "/api/v1/llm-gateway/v1/chat/completions",
        headers={"Authorization": f"Bearer {llm_key}"},
        json={
            "model": published_model,
            "messages": [{"role": "user", "content": "hello"}],
        },
    )
    assert gateway_response.status_code == 200, gateway_response.text
    assert gateway_response.json()["usage"]["total_tokens"] == 12

    async with async_session() as db:
        request_row = (
            await db.execute(
                select(LLMGatewayRequest).order_by(LLMGatewayRequest.created_at.desc()).limit(1)
            )
        ).scalar_one()
        usage_row = (
            await db.execute(
                select(TokenUsage)
                .where(TokenUsage.gateway_request_id == request_row.id)
                .order_by(TokenUsage.created_at.desc())
                .limit(1)
            )
        ).scalar_one()

    assert request_row.model_requested == published_model
    assert request_row.record_status == "recorded"
    assert request_row.total_tokens == 12
    assert request_row.client_key_id is not None
    assert usage_row.client_key_id == request_row.client_key_id
    assert usage_row.gateway_request_id == request_row.id
    assert usage_row.charged_tokens == 12
    assert usage_row.source_type == "external_app"


@pytest.mark.asyncio
async def test_openclaw_managed_key_requires_bound_instance(
    client: AsyncClient,
    client_with_auth: AsyncClient,
):
    async with async_session() as db:
        admin = (await db.execute(select(User).where(User.username == "admin"))).scalar_one()
        bound_instance_id = uuid.uuid4()
        _, raw_key = await key_svc.create_llm_client_key(
            db,
            user_id=admin.id,
            name="Managed OpenClaw Test",
            source_type="openclaw_managed",
            metadata_json={"instance_id": str(bound_instance_id)},
        )
        await db.commit()

    response = await client.get(
        "/api/v1/llm-gateway/v1/models",
        headers={
            "Authorization": f"Bearer {raw_key}",
            "X-SoulStore-Source-Type": "openclaw",
            "X-SoulStore-Instance-Id": str(uuid.uuid4()),
        },
    )
    assert response.status_code == 403, response.text
    assert "bound instance id" in response.text
