from __future__ import annotations

from pathlib import Path

import pytest

from soul_desktop_runtime.server import (
    DesktopRuntimeServer,
    ModelConfig,
    ProviderConfig,
    StartRunParams,
)


class RecordingServer(DesktopRuntimeServer):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[dict] = []

    async def send_message(self, payload: dict) -> None:  # type: ignore[override]
        self.messages.append(payload)


def build_provider() -> ProviderConfig:
    return ProviderConfig(
        providerId="provider-test",
        name="test-provider",
        displayName="Test Provider",
        apiType="test",
        baseUrl="test://local",
        apiKeyRef="",
        enabled=True,
    )


def build_model(**config) -> ModelConfig:
    return ModelConfig(
        modelId="model-test",
        providerId="provider-test",
        name="test-model",
        displayName="Test Model",
        description="",
        supportsTools=True,
        temperature=0.2,
        maxTokens=None,
        enabled=True,
        sortOrder=100,
        config=config,
    )


def build_params(tmp_path: Path, *, mode: str, model: ModelConfig) -> StartRunParams:
    return StartRunParams(
        runId=f"run-{mode}",
        sessionId=f"session-{mode}",
        workspaceId="workspace-1",
        workspaceName="Alpha Workspace",
        workspaceType="local_temp",
        workspaceRoot=str(tmp_path),
        message="请帮我整理一份总结",
        contextRefs=["brief.md"],
        mode=mode,
        modelProvider=build_provider(),
        modelConfig=model,
        history=[],
    )


@pytest.mark.asyncio
async def test_handle_test_model_works_with_test_provider() -> None:
    server = RecordingServer()
    result = await server.handle_test_model(
        build_provider(),
        build_model(output_text="OK"),
        None,
    )

    assert result["ok"] is True
    assert result["detail"] == "OK"


@pytest.mark.asyncio
async def test_execute_run_emits_text_completion_events(tmp_path: Path) -> None:
    (tmp_path / "brief.md").write_text("项目背景", encoding="utf-8")
    server = RecordingServer()
    await server.execute_run(
        build_params(tmp_path, mode="ask", model=build_model(output_text="已生成回答")),
    )

    event_types = [
        item["event"]["type"]
        for item in server.messages
        if item.get("type") == "event"
    ]
    assert "message.completed" in event_types
    assert "run.completed" in event_types


@pytest.mark.asyncio
async def test_execute_run_emits_tool_proposal_for_agent_mode(tmp_path: Path) -> None:
    (tmp_path / "brief.md").write_text("项目背景", encoding="utf-8")
    server = RecordingServer()
    await server.execute_run(
        build_params(
            tmp_path,
            mode="agent",
            model=build_model(
                structured_output={
                    "assistant_reply": "我先整理了一版文件提议。",
                    "plan_summary": "1. 读取上下文\n2. 生成总结\n3. 等待审批",
                    "proposed_actions": [
                        {
                            "type": "write_file",
                            "path": "summary.md",
                            "reason": "生成会议总结文件",
                            "content": "# 总结\n\n已整理完成",
                            "overwrite": False,
                        }
                    ],
                }
            ),
        ),
    )

    events = [
        item["event"]
        for item in server.messages
        if item.get("type") == "event"
    ]
    assert any(event["type"] == "run.plan_ready" for event in events)
    assert any(event["type"] == "tool.proposed" for event in events)
