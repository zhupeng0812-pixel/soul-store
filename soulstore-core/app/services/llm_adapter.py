"""统一的 LLM API 调用适配器 —— 支持 OpenAI / Anthropic / Google / Ollama 协议。"""

from __future__ import annotations

import json
import logging
import time
from dataclasses import dataclass, field
from typing import AsyncIterator

import httpx

logger = logging.getLogger(__name__)


@dataclass
class LLMTestResult:
    success: bool
    latency_ms: int
    first_token_ms: int | None = None
    message: str = ""
    response_preview: str | None = None
    error: dict | None = None


class LLMAdapter:
    """统一的 LLM API 调用适配器"""

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(timeout=30.0)

    async def close(self) -> None:
        await self._client.aclose()

    # ── Test Connection ─────────────────────────────────────────

    async def test_connection(
        self, api_type: str, base_url: str, api_key: str
    ) -> LLMTestResult:
        """Test provider connectivity with a minimal request."""
        start = time.monotonic()
        try:
            if api_type in ("openai-completions", "openai-responses"):
                return await self._test_openai_models(base_url, api_key)
            elif api_type == "anthropic-messages":
                return await self._test_anthropic_models(base_url, api_key)
            elif api_type == "google-generative-ai":
                return await self._test_google_models(base_url, api_key)
            elif api_type == "ollama":
                return await self._test_ollama(base_url)
            else:
                return LLMTestResult(
                    success=False,
                    latency_ms=int((time.monotonic() - start) * 1000),
                    message=f"Unsupported api_type: {api_type}",
                    error={"type": "unsupported_api_type", "detail": api_type},
                )
        except Exception as exc:
            return LLMTestResult(
                success=False,
                latency_ms=int((time.monotonic() - start) * 1000),
                message=str(exc),
                error={"type": type(exc).__name__, "detail": str(exc)},
            )

    async def test_completion(
        self, api_type: str, base_url: str, api_key: str, model_id: str
    ) -> LLMTestResult:
        """Test specific model availability."""
        start = time.monotonic()
        try:
            if api_type == "openai-completions":
                return await self._test_openai(base_url, api_key, model=model_id)
            elif api_type == "openai-responses":
                return await self._test_openai_responses(base_url, api_key, model=model_id)
            elif api_type == "anthropic-messages":
                return await self._test_anthropic(base_url, api_key, model=model_id)
            elif api_type == "google-generative-ai":
                return await self._test_google(base_url, api_key, model=model_id)
            elif api_type == "ollama":
                return await self._test_ollama_model(base_url, model=model_id)
            else:
                return LLMTestResult(
                    success=False,
                    latency_ms=int((time.monotonic() - start) * 1000),
                    message=f"Unsupported api_type: {api_type}",
                    error={"type": "unsupported_api_type", "detail": api_type},
                )
        except Exception as exc:
            return LLMTestResult(
                success=False,
                latency_ms=int((time.monotonic() - start) * 1000),
                message=str(exc),
                error={"type": type(exc).__name__, "detail": str(exc)},
            )

    # ── Streaming Chat Completion ───────────────────────────────

    async def chat_completion_stream(
        self,
        api_type: str,
        base_url: str,
        api_key: str,
        model_id: str,
        messages: list[dict],
        max_tokens: int = 4096,
        temperature: float = 0.7,
        top_p: float = 1.0,
    ) -> AsyncIterator[tuple[str, dict | None]]:
        """Streaming chat completion. Yields (delta_text, usage_dict_or_none) tuples.

        Last yield has usage dict: {"input_tokens": int, "output_tokens": int}.
        """
        if api_type in ("openai-completions", "openai-responses"):
            async for item in self._stream_openai(
                base_url, api_key, model_id, messages, max_tokens, temperature, top_p,
                use_responses_api=(api_type == "openai-responses"),
            ):
                yield item
        elif api_type == "anthropic-messages":
            async for item in self._stream_anthropic(
                base_url, api_key, model_id, messages, max_tokens, temperature, top_p
            ):
                yield item
        elif api_type == "google-generative-ai":
            async for item in self._stream_google(
                base_url, api_key, model_id, messages, max_tokens, temperature, top_p
            ):
                yield item
        elif api_type == "ollama":
            async for item in self._stream_ollama(
                base_url, model_id, messages, max_tokens, temperature, top_p
            ):
                yield item
        else:
            raise ValueError(f"Unsupported api_type: {api_type}")

    # ── Internal: Lightweight Model-List Tests ──────────────────

    async def _test_openai_models(self, base_url: str, api_key: str) -> LLMTestResult:
        """Use GET /models to verify connectivity without needing a specific model name."""
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/models"
        headers = {"Authorization": f"Bearer {api_key}"}
        resp = await self._client.get(url, headers=headers)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            models = data.get("data", [])
            model_names = [m.get("id", "") for m in models[:5]]
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message=f"Connection successful. Available models: {', '.join(model_names) or 'none'}",
                response_preview=", ".join(model_names) or None,
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    async def _test_anthropic_models(self, base_url: str, api_key: str) -> LLMTestResult:
        """Use GET /v1/models to verify Anthropic connectivity."""
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/v1/models"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
        }
        resp = await self._client.get(url, headers=headers)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            models = data.get("data", [])
            model_names = [m.get("id", "") for m in models[:5]]
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message=f"Connection successful. Available models: {', '.join(model_names) or 'none'}",
                response_preview=", ".join(model_names) or None,
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    async def _test_google_models(self, base_url: str, api_key: str) -> LLMTestResult:
        """Use GET /models to verify Google Generative AI connectivity."""
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/models?key={api_key}&pageSize=5"
        resp = await self._client.get(url)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            models = data.get("models", [])
            model_names = [m.get("name", "") for m in models[:5]]
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message=f"Connection successful. Available models: {', '.join(model_names) or 'none'}",
                response_preview=", ".join(model_names) or None,
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    # ── Internal: OpenAI Responses API ──────────────────────────

    async def _test_openai_responses(
        self, base_url: str, api_key: str, model: str
    ) -> LLMTestResult:
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/responses"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "max_output_tokens": 1,
            "input": [{"role": "user", "content": "hi"}],
        }
        resp = await self._client.post(url, json=payload, headers=headers)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            preview = ""
            for item in data.get("output", []):
                for c in item.get("content", []):
                    if c.get("type") == "output_text":
                        preview = c.get("text", "")
                        break
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message="Connection successful",
                response_preview=preview[:200] if preview else None,
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    # ── Internal: OpenAI Compatible ─────────────────────────────

    async def _test_openai(
        self, base_url: str, api_key: str, model: str
    ) -> LLMTestResult:
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/chat/completions"
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        payload = {
            "model": model,
            "max_tokens": 1,
            "messages": [{"role": "user", "content": "hi"}],
        }
        resp = await self._client.post(url, json=payload, headers=headers)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            preview = ""
            choices = data.get("choices", [])
            if choices:
                preview = (choices[0].get("message") or {}).get("content", "")
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message="Connection successful",
                response_preview=preview[:200] if preview else None,
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    async def _stream_openai(
        self,
        base_url: str,
        api_key: str,
        model_id: str,
        messages: list[dict],
        max_tokens: int,
        temperature: float,
        top_p: float,
        use_responses_api: bool = False,
    ) -> AsyncIterator[tuple[str, dict | None]]:
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        usage: dict | None = None

        if use_responses_api:
            url = f"{base_url.rstrip('/')}/responses"
            payload = {
                "model": model_id,
                "temperature": temperature,
                "top_p": top_p,
                "stream": True,
                "input": [{"role": m["role"], "content": m["content"]} for m in messages],
            }
            if max_tokens:
                payload["max_output_tokens"] = max_tokens
            async with self._client.stream(
                "POST", url, json=payload, headers=headers, timeout=120.0
            ) as response:
                if not response.is_success:
                    body = await response.aread()
                    body_text = body.decode(errors="replace")[:1000]
                    logger.error(
                        f"[llm-adapter] OpenAI responses stream error {response.status_code} "
                        f"url={url} model={model_id} body={body_text}"
                    )
                    raise httpx.HTTPStatusError(
                        f"HTTP {response.status_code}: {body_text}",
                        request=response.request,
                        response=response,
                    )
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    event_type = chunk.get("type", "")
                    if event_type == "response.output_text.delta":
                        text = chunk.get("delta", "")
                        if text:
                            yield text, None
                    elif event_type == "response.completed":
                        resp_obj = chunk.get("response", {})
                        u = resp_obj.get("usage", {})
                        if u:
                            usage = {
                                "input_tokens": u.get("input_tokens", 0),
                                "output_tokens": u.get("output_tokens", 0),
                            }
        else:
            url = f"{base_url.rstrip('/')}/chat/completions"
            payload: dict = {
                "model": model_id,
                "messages": messages,
                "temperature": temperature,
                "top_p": top_p,
                "stream": True,
            }
            # Only include max_tokens when it has a valid value; some providers
            # reject the field when it is null / 0.
            if max_tokens:
                payload["max_tokens"] = max_tokens
            # stream_options.include_usage is an OpenAI-specific extension;
            # many OpenAI-compatible providers (StepFun, etc.) return 400 if present.
            if "openai.com" in base_url:
                payload["stream_options"] = {"include_usage": True}
            async with self._client.stream(
                "POST", url, json=payload, headers=headers, timeout=120.0
            ) as response:
                if not response.is_success:
                    body = await response.aread()
                    body_text = body.decode(errors="replace")[:1000]
                    logger.error(
                        f"[llm-adapter] OpenAI stream error {response.status_code} "
                        f"url={url} model={model_id} body={body_text}"
                    )
                    raise httpx.HTTPStatusError(
                        f"HTTP {response.status_code}: {body_text}",
                        request=response.request,
                        response=response,
                    )
                async for line in response.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    data_str = line[6:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                    except json.JSONDecodeError:
                        continue
                    if chunk.get("usage"):
                        u = chunk["usage"]
                        usage = {
                            "input_tokens": u.get("prompt_tokens", 0),
                            "output_tokens": u.get("completion_tokens", 0),
                        }
                    choices = chunk.get("choices", [])
                    if choices:
                        delta = choices[0].get("delta", {})
                        content = delta.get("content", "")
                        if content:
                            yield content, None

        if usage:
            yield "", usage

    # ── Internal: Anthropic Messages ────────────────────────────

    async def _test_anthropic(
        self, base_url: str, api_key: str, model: str
    ) -> LLMTestResult:
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/v1/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "max_tokens": 1,
            "messages": [{"role": "user", "content": "hi"}],
        }
        resp = await self._client.post(url, json=payload, headers=headers)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            preview = ""
            content = data.get("content", [])
            if content:
                preview = content[0].get("text", "")
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message="Connection successful",
                response_preview=preview[:200] if preview else None,
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    async def _stream_anthropic(
        self,
        base_url: str,
        api_key: str,
        model_id: str,
        messages: list[dict],
        max_tokens: int,
        temperature: float,
        top_p: float,
    ) -> AsyncIterator[tuple[str, dict | None]]:
        url = f"{base_url.rstrip('/')}/v1/messages"
        headers = {
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model_id,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "top_p": top_p,
            "stream": True,
        }
        usage: dict = {"input_tokens": 0, "output_tokens": 0}
        async with self._client.stream(
            "POST", url, json=payload, headers=headers, timeout=120.0
        ) as response:
            response.raise_for_status()
            event_type = ""
            async for line in response.aiter_lines():
                if line.startswith("event: "):
                    event_type = line[7:].strip()
                    continue
                if not line.startswith("data: "):
                    continue
                data_str = line[6:].strip()
                try:
                    chunk = json.loads(data_str)
                except json.JSONDecodeError:
                    continue

                if event_type == "message_start":
                    msg_usage = chunk.get("message", {}).get("usage", {})
                    usage["input_tokens"] = msg_usage.get("input_tokens", 0)
                elif event_type == "content_block_delta":
                    delta = chunk.get("delta", {})
                    text = delta.get("text", "")
                    if text:
                        yield text, None
                elif event_type == "message_delta":
                    delta_usage = chunk.get("usage", {})
                    usage["output_tokens"] = delta_usage.get("output_tokens", 0)
                elif event_type == "message_stop":
                    break
        yield "", usage

    # ── Internal: Google Generative AI ──────────────────────────

    async def _test_google(
        self, base_url: str, api_key: str, model: str
    ) -> LLMTestResult:
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/models/{model}:generateContent?key={api_key}"
        payload = {
            "contents": [{"parts": [{"text": "hi"}]}],
            "generationConfig": {"maxOutputTokens": 1},
        }
        resp = await self._client.post(url, json=payload)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            preview = ""
            candidates = data.get("candidates", [])
            if candidates:
                parts = candidates[0].get("content", {}).get("parts", [])
                if parts:
                    preview = parts[0].get("text", "")
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message="Connection successful",
                response_preview=preview[:200] if preview else None,
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    async def _stream_google(
        self,
        base_url: str,
        api_key: str,
        model_id: str,
        messages: list[dict],
        max_tokens: int,
        temperature: float,
        top_p: float,
    ) -> AsyncIterator[tuple[str, dict | None]]:
        url = (
            f"{base_url.rstrip('/')}/models/{model_id}:streamGenerateContent"
            f"?alt=sse&key={api_key}"
        )
        # Convert OpenAI-style messages to Google format
        contents = []
        for msg in messages:
            role = "user" if msg["role"] in ("user", "system") else "model"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})
        payload = {
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": max_tokens,
                "temperature": temperature,
                "topP": top_p,
            },
        }
        usage: dict = {"input_tokens": 0, "output_tokens": 0}
        async with self._client.stream(
            "POST", url, json=payload, timeout=120.0
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.startswith("data: "):
                    continue
                data_str = line[6:].strip()
                try:
                    chunk = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                candidates = chunk.get("candidates", [])
                if candidates:
                    parts = candidates[0].get("content", {}).get("parts", [])
                    for part in parts:
                        text = part.get("text", "")
                        if text:
                            yield text, None
                # Capture usage metadata
                usage_meta = chunk.get("usageMetadata", {})
                if usage_meta:
                    usage["input_tokens"] = usage_meta.get("promptTokenCount", 0)
                    usage["output_tokens"] = usage_meta.get("candidatesTokenCount", 0)
        yield "", usage

    # ── Internal: Ollama ────────────────────────────────────────

    async def _test_ollama(self, base_url: str) -> LLMTestResult:
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/api/tags"
        resp = await self._client.get(url)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            models = data.get("models", [])
            model_names = [m.get("name", "") for m in models[:5]]
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message=f"Connected. Available models: {', '.join(model_names) or 'none'}",
                response_preview=json.dumps(model_names),
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    async def _test_ollama_model(self, base_url: str, model: str) -> LLMTestResult:
        start = time.monotonic()
        url = f"{base_url.rstrip('/')}/api/chat"
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": "hi"}],
            "stream": False,
            "options": {"num_predict": 1},
        }
        resp = await self._client.post(url, json=payload, timeout=60.0)
        latency = int((time.monotonic() - start) * 1000)
        if resp.status_code == 200:
            data = resp.json()
            preview = data.get("message", {}).get("content", "")
            return LLMTestResult(
                success=True,
                latency_ms=latency,
                message="Model available",
                response_preview=preview[:200] if preview else None,
            )
        return LLMTestResult(
            success=False,
            latency_ms=latency,
            message=f"HTTP {resp.status_code}",
            error={"status_code": resp.status_code, "body": resp.text[:500]},
        )

    async def _stream_ollama(
        self,
        base_url: str,
        model_id: str,
        messages: list[dict],
        max_tokens: int,
        temperature: float,
        top_p: float,
    ) -> AsyncIterator[tuple[str, dict | None]]:
        url = f"{base_url.rstrip('/')}/api/chat"
        payload = {
            "model": model_id,
            "messages": messages,
            "stream": True,
            "options": {
                "num_predict": max_tokens,
                "temperature": temperature,
                "top_p": top_p,
            },
        }
        usage: dict = {"input_tokens": 0, "output_tokens": 0}
        async with self._client.stream(
            "POST", url, json=payload, timeout=120.0
        ) as response:
            response.raise_for_status()
            async for line in response.aiter_lines():
                if not line.strip():
                    continue
                try:
                    chunk = json.loads(line)
                except json.JSONDecodeError:
                    continue
                content = chunk.get("message", {}).get("content", "")
                if content:
                    yield content, None
                if chunk.get("done"):
                    usage["input_tokens"] = chunk.get("prompt_eval_count", 0)
                    usage["output_tokens"] = chunk.get("eval_count", 0)
        yield "", usage


# Module-level singleton
llm_adapter = LLMAdapter()
