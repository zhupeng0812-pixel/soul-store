"""Local runtime daemon for Soul Desktop using PydanticAI."""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field
from pydantic_ai import Agent, RunContext
from pydantic_ai.messages import (
    FunctionToolCallEvent,
    FunctionToolResultEvent,
    PartDeltaEvent,
    TextPartDelta,
)
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.providers.openai import OpenAIProvider
from pydantic_ai.run import AgentRunResultEvent


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def sanitize_relative_path(target_path: str | None) -> str:
    cleaned = (target_path or "").replace("\\", "/").lstrip("/")
    if cleaned in {"", "."}:
        return ""
    return cleaned


def resolve_workspace_path(workspace_root: str, relative_path: str | None = "") -> Path:
    root = Path(workspace_root).expanduser().resolve()
    target = (root / sanitize_relative_path(relative_path)).resolve()
    if target != root and root not in target.parents:
        raise ValueError("Path escapes workspace root")
    return target


def is_text_file(file_path: Path) -> bool:
    if file_path.suffix.lower() in {
        ".txt",
        ".md",
        ".markdown",
        ".json",
        ".csv",
        ".yaml",
        ".yml",
        ".py",
        ".js",
        ".ts",
        ".tsx",
        ".jsx",
        ".vue",
        ".html",
        ".css",
        ".scss",
        ".sh",
        ".sql",
        ".xml",
    }:
        return True
    try:
        chunk = file_path.read_bytes()[:512]
    except OSError:
        return False
    return b"\x00" not in chunk


def list_workspace_snapshot(workspace_root: str, max_entries: int = 80, max_depth: int = 3) -> list[str]:
    root = resolve_workspace_path(workspace_root)
    rows: list[str] = []

    def walk(current: Path, depth: int) -> None:
        if depth > max_depth or len(rows) >= max_entries:
            return
        try:
            entries = sorted(
                current.iterdir(),
                key=lambda item: (not item.is_dir(), item.name.lower()),
            )
        except OSError:
            return

        for entry in entries:
            if entry.name.startswith("."):
                continue
            try:
                relative = entry.relative_to(root).as_posix()
            except ValueError:
                continue
            rows.append(f"{relative}/" if entry.is_dir() else relative)
            if len(rows) >= max_entries:
                return
            if entry.is_dir():
                walk(entry, depth + 1)

    walk(root, 0)
    return rows


def read_context_files(workspace_root: str, context_refs: list[str], max_files: int = 8) -> list[dict[str, str]]:
    root = resolve_workspace_path(workspace_root)
    rows: list[dict[str, str]] = []
    for ref in context_refs[:max_files]:
        try:
            target = resolve_workspace_path(str(root), ref)
            if not target.is_file() or not is_text_file(target) or target.stat().st_size > 160_000:
                continue
            rows.append(
                {
                    "relativePath": sanitize_relative_path(ref),
                    "content": target.read_text("utf-8")[:8000],
                }
            )
        except (OSError, UnicodeDecodeError, ValueError):
            continue
    return rows


def read_local_shell_assets(workspace_root: str) -> list[str]:
    shell_root = resolve_workspace_path(workspace_root, ".soul-shell")
    files = [
        ("SOUL.md", "身份记忆"),
        ("MEMORY.md", "长期记忆"),
        ("TOOLS.md", "工具边界"),
    ]
    rows: list[str] = []
    for filename, label in files:
        target = shell_root / filename
        try:
            rows.append(f"{label} ({filename})\n---\n{target.read_text('utf-8')[:4000]}")
        except (OSError, UnicodeDecodeError):
            continue
    return rows


class ProviderConfig(BaseModel):
    providerId: str
    name: str
    displayName: str
    apiType: str
    baseUrl: str
    apiKeyRef: str = ""
    enabled: bool = True
    config: dict[str, Any] = Field(default_factory=dict)


class ModelConfig(BaseModel):
    modelId: str
    providerId: str
    name: str
    displayName: str
    description: str = ""
    supportsTools: bool = True
    temperature: float | None = None
    maxTokens: int | None = None
    enabled: bool = True
    sortOrder: int = 100
    config: dict[str, Any] = Field(default_factory=dict)


class ProposedAction(BaseModel):
    type: Literal["write_file"] = "write_file"
    path: str
    reason: str
    content: str
    overwrite: bool = False


class AgentProposalOutput(BaseModel):
    assistant_reply: str = ""
    plan_summary: str = ""
    proposed_actions: list[ProposedAction] = Field(default_factory=list)


class RuntimeDeps(BaseModel):
    workspace_root: str
    mode: Literal["ask", "plan", "agent"]
    context_refs: list[str] = Field(default_factory=list)
    shell_assets: list[str] = Field(default_factory=list)
    history_transcript: str = ""
    workspace_snapshot: list[str] = Field(default_factory=list)


class StartRunParams(BaseModel):
    runId: str
    sessionId: str
    workspaceId: str
    workspaceName: str
    workspaceType: str
    shellBindingType: str | None = None
    shellName: str | None = None
    workspaceRoot: str
    outputRoot: str | None = None
    message: str
    contextRefs: list[str] = Field(default_factory=list)
    mode: Literal["ask", "plan", "agent"]
    modelProvider: ProviderConfig
    modelConfig: ModelConfig
    apiKey: str | None = None
    history: list[dict[str, Any]] = Field(default_factory=list)


class RespondToolParams(BaseModel):
    runId: str
    toolCallId: str
    decision: Literal["approve", "reject"]
    targetRelativePath: str | None = None


@dataclass
class PendingWriteProposal:
    run_id: str
    session_id: str
    workspace_id: str
    workspace_root: str
    tool_call_id: str
    target_relative_path: str
    content: str
    summary: str
    overwrite: bool
    existing_preview: str


def build_history_transcript(history: list[dict[str, Any]]) -> str:
    rows: list[str] = []
    for item in history[-12:]:
        role = str(item.get("role") or "assistant")
        content = str(item.get("content") or "").strip()
        if not content:
            continue
        rows.append(f"{role.upper()}:\n{content[:2000]}")
    return "\n\n".join(rows)


def build_prompt(
    params: StartRunParams,
    deps: RuntimeDeps,
    context_files: list[dict[str, str]],
) -> str:
    sections = [f"工作区: {params.workspaceName}"]
    if params.shellName:
        sections.append(f"当前本地 Shell: {params.shellName}")
    if deps.shell_assets:
        shell_assets_text = "\n\n".join(deps.shell_assets)
        sections.append(f"本地 Shell 记忆:\n{shell_assets_text}")
    if deps.workspace_snapshot:
        sections.append(
            "工作区文件概览:\n" + "\n".join(f"- {item}" for item in deps.workspace_snapshot[:80])
        )
    if context_files:
        sections.append(
            "上下文文件:\n"
            + "\n\n".join(
                f"文件: {item['relativePath']}\n---\n{item['content']}" for item in context_files
            )
        )
    if deps.history_transcript:
        sections.append(f"当前会话历史:\n{deps.history_transcript}")
    sections.append(f"用户任务:\n{params.message}")
    return "\n\n".join(section for section in sections if section.strip())


def create_default_proposal(params: StartRunParams, assistant_reply: str) -> ProposedAction:
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    primary_ref = sanitize_relative_path(params.contextRefs[0]) if params.contextRefs else ""
    return ProposedAction(
        path=primary_ref or f"result-{timestamp}.md",
        reason="根据当前任务整理出可直接审阅的文件结果，待用户确认后写入工作区。",
        content=assistant_reply or "# 结果\n\n暂无内容\n",
        overwrite=bool(primary_ref),
    )


def build_model(provider: ProviderConfig, model: ModelConfig, api_key: str | None):
    if provider.apiType == "test" or provider.baseUrl.startswith("test://"):
        if model.config.get("structured_output") is not None:
            return TestModel(
                call_tools=[],
                custom_output_args=model.config["structured_output"],
            )
        return TestModel(
            call_tools=[],
            custom_output_text=str(model.config.get("output_text") or "OK"),
        )

    base_url = provider.baseUrl.rstrip("/")
    if provider.apiType == "ollama" and not base_url.endswith("/v1"):
        base_url = f"{base_url}/v1"
    if not base_url:
        raise ValueError("模型 provider 缺少 baseUrl")

    provider_client = OpenAIProvider(
        base_url=base_url,
        api_key=api_key or ("ollama" if provider.apiType == "ollama" else None),
    )
    return OpenAIChatModel(model.name, provider=provider_client)


TEXT_AGENT = Agent[RuntimeDeps, str]()
STRUCTURED_AGENT = Agent[RuntimeDeps, AgentProposalOutput](output_type=AgentProposalOutput)
MODEL_TEST_AGENT = Agent[None, str]()


@TEXT_AGENT.tool
@STRUCTURED_AGENT.tool
async def list_workspace_tree(ctx: RunContext[RuntimeDeps]) -> str:
    items = list_workspace_snapshot(ctx.deps.workspace_root)
    return "\n".join(items[:80]) or "(empty workspace)"


@TEXT_AGENT.tool
@STRUCTURED_AGENT.tool
async def read_text_file(ctx: RunContext[RuntimeDeps], relative_path: str) -> str:
    normalized = sanitize_relative_path(relative_path)
    if ctx.deps.mode == "ask" and ctx.deps.context_refs and normalized not in ctx.deps.context_refs:
        raise RuntimeError("Ask 模式只允许读取已加入上下文的文件。")
    target = resolve_workspace_path(ctx.deps.workspace_root, normalized)
    if not target.is_file() or not is_text_file(target):
        raise RuntimeError("只允许读取工作区中的文本文件。")
    return target.read_text("utf-8")[:12000]


@TEXT_AGENT.tool
@STRUCTURED_AGENT.tool
async def search_in_workspace(
    ctx: RunContext[RuntimeDeps],
    query: str,
    limit: int = 12,
) -> list[dict[str, Any]]:
    if ctx.deps.mode == "ask":
        raise RuntimeError("Ask 模式不支持全工作区搜索，请优先使用已选上下文文件。")

    root = resolve_workspace_path(ctx.deps.workspace_root)
    results: list[dict[str, Any]] = []
    needle = query.strip().lower()
    if not needle:
        return results

    for target in root.rglob("*"):
        if len(results) >= limit:
            break
        if not target.is_file() or target.name.startswith(".") or not is_text_file(target):
            continue
        try:
            content = target.read_text("utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if needle not in content.lower():
            continue
        lines = content.splitlines()
        for index, line in enumerate(lines, start=1):
            if needle in line.lower():
                results.append(
                    {
                        "path": target.relative_to(root).as_posix(),
                        "line": index,
                        "snippet": line[:200],
                    }
                )
                break
    return results


class DesktopRuntimeServer:
    def __init__(self) -> None:
        self.run_tasks: dict[str, asyncio.Task[Any]] = {}
        self.pending_writes: dict[str, PendingWriteProposal] = {}
        self.write_lock = asyncio.Lock()

    async def send_message(self, payload: dict[str, Any]) -> None:
        async with self.write_lock:
            print(json.dumps(payload, ensure_ascii=False), flush=True)

    async def send_reply(self, request_id: str, ok: bool, result: Any) -> None:
        payload = {"type": "reply", "id": request_id, "ok": ok}
        if ok:
            payload["result"] = result
        else:
            payload["error"] = result
        await self.send_message(payload)

    async def send_event(
        self,
        run_id: str,
        session_id: str,
        workspace_id: str,
        event_type: str,
        payload: dict[str, Any] | None = None,
    ) -> None:
        await self.send_message(
            {
                "type": "event",
                "event": {
                    "eventId": str(uuid4()),
                    "runId": run_id,
                    "sessionId": session_id,
                    "workspaceId": workspace_id,
                    "origin": "local",
                    "type": event_type,
                    "payload": payload or {},
                    "createdAt": now_iso(),
                },
            }
        )

    async def emit_state_changed(
        self,
        run_id: str,
        session_id: str,
        workspace_id: str,
        state: str,
        summary: str,
    ) -> None:
        await self.send_event(
            run_id,
            session_id,
            workspace_id,
            "run.state_changed",
            {"state": state, "summary": summary},
        )

    async def emit_step(
        self,
        run_id: str,
        session_id: str,
        workspace_id: str,
        event_type: Literal["step.started", "step.completed"],
        step_key: str,
        title: str,
        detail: str,
        extra: dict[str, Any] | None = None,
    ) -> None:
        payload = {"stepKey": step_key, "title": title, "detail": detail}
        if extra:
            payload.update(extra)
        await self.send_event(run_id, session_id, workspace_id, event_type, payload)

    async def handle_request(self, request: dict[str, Any]) -> None:
        request_id = request.get("id")
        method = request.get("method")
        params = request.get("params") or {}
        if not request_id or not method:
            return

        try:
            if method == "runtime.startRun":
                result = await self.handle_start_run(StartRunParams.model_validate(params))
            elif method == "runtime.respondTool":
                result = await self.handle_tool_response(RespondToolParams.model_validate(params))
            elif method == "runtime.cancelRun":
                result = await self.handle_cancel_run(str(params.get("runId") or ""))
            elif method == "runtime.testModel":
                provider = ProviderConfig.model_validate(params.get("modelProvider") or {})
                model = ModelConfig.model_validate(params.get("modelConfig") or {})
                result = await self.handle_test_model(provider, model, params.get("apiKey"))
            elif method == "runtime.testProvider":
                provider = ProviderConfig.model_validate(params.get("modelProvider") or {})
                model = ModelConfig.model_validate(params.get("modelConfig") or {})
                result = await self.handle_test_model(provider, model, params.get("apiKey"))
            else:
                raise ValueError(f"Unknown method: {method}")
            await self.send_reply(request_id, True, result)
        except Exception as error:  # noqa: BLE001
            await self.send_reply(request_id, False, str(error))

    async def handle_start_run(self, params: StartRunParams) -> dict[str, Any]:
        task = asyncio.create_task(self.execute_run(params))
        self.run_tasks[params.runId] = task
        task.add_done_callback(lambda _: self.run_tasks.pop(params.runId, None))
        return {"ok": True}

    async def execute_run(self, params: StartRunParams) -> None:
        await self.send_event(params.runId, params.sessionId, params.workspaceId, "run.created", {"mode": params.mode})
        await self.emit_state_changed(params.runId, params.sessionId, params.workspaceId, "created", "运行已创建")
        await self.send_event(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "run.mode_selected",
            {"mode": params.mode, "modelId": params.modelConfig.modelId},
        )

        context_files = read_context_files(params.workspaceRoot, params.contextRefs)
        shell_assets = read_local_shell_assets(params.workspaceRoot) if params.workspaceType == "local_shell" else []
        deps = RuntimeDeps(
            workspace_root=params.workspaceRoot,
            mode=params.mode,
            context_refs=params.contextRefs,
            shell_assets=shell_assets,
            history_transcript=build_history_transcript(params.history),
            workspace_snapshot=list_workspace_snapshot(params.workspaceRoot),
        )
        prompt = build_prompt(params, deps, context_files)
        model = build_model(params.modelProvider, params.modelConfig, params.apiKey)
        model_settings = {
            "temperature": params.modelConfig.temperature
            if params.modelConfig.temperature is not None
            else 0.2
        }
        if params.modelConfig.maxTokens:
            model_settings["max_tokens"] = params.modelConfig.maxTokens

        try:
            if params.mode == "agent":
                await self.run_agent_mode(params, deps, prompt, model, model_settings)
            else:
                await self.run_text_mode(params, deps, prompt, model, model_settings)
        except asyncio.CancelledError:
            await self.emit_state_changed(
                params.runId,
                params.sessionId,
                params.workspaceId,
                "cancelled",
                "任务已取消",
            )
            raise
        except Exception as error:  # noqa: BLE001
            await self.send_event(
                params.runId,
                params.sessionId,
                params.workspaceId,
                "run.failed",
                {"error": str(error)},
            )

    async def run_text_mode(
        self,
        params: StartRunParams,
        deps: RuntimeDeps,
        prompt: str,
        model: Any,
        model_settings: dict[str, Any],
    ) -> None:
        if params.mode == "plan":
            await self.emit_state_changed(
                params.runId,
                params.sessionId,
                params.workspaceId,
                "planning",
                "正在生成任务计划",
            )
            await self.send_event(params.runId, params.sessionId, params.workspaceId, "run.planning_started")
        else:
            await self.emit_state_changed(
                params.runId,
                params.sessionId,
                params.workspaceId,
                "running",
                "正在生成回答",
            )

        await self.emit_step(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "step.started",
            "compose_response",
            "调用本地智能体",
            "PydanticAI 正在调用模型并按需读取上下文。",
        )

        final_text = ""
        async for event in TEXT_AGENT.run_stream_events(
            prompt,
            deps=deps,
            model=model,
            instructions=self.build_text_instructions(params.mode),
            model_settings=model_settings,
        ):
            if isinstance(event, PartDeltaEvent) and isinstance(event.delta, TextPartDelta):
                if event.delta.content_delta:
                    final_text += event.delta.content_delta
                    await self.send_event(
                        params.runId,
                        params.sessionId,
                        params.workspaceId,
                        "message.delta",
                        {"delta": event.delta.content_delta, "role": "assistant"},
                    )
            elif isinstance(event, FunctionToolCallEvent):
                await self.emit_step(
                    params.runId,
                    params.sessionId,
                    params.workspaceId,
                    "step.started",
                    f"tool-{event.part.tool_call_id}",
                    f"读取工具 · {event.part.tool_name}",
                    "智能体正在读取工作区上下文。",
                    {"toolName": event.part.tool_name, "toolCallId": event.part.tool_call_id},
                )
            elif isinstance(event, FunctionToolResultEvent):
                await self.emit_step(
                    params.runId,
                    params.sessionId,
                    params.workspaceId,
                    "step.completed",
                    f"tool-{event.result.tool_call_id}",
                    f"完成工具 · {event.result.tool_name}",
                    "上下文读取已完成。",
                    {"toolName": event.result.tool_name, "toolCallId": event.result.tool_call_id},
                )
            elif isinstance(event, AgentRunResultEvent):
                final_text = str(event.result.output or final_text)

        await self.send_event(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "message.completed",
            {"content": final_text, "role": "assistant"},
        )
        if params.mode == "plan":
            await self.send_event(
                params.runId,
                params.sessionId,
                params.workspaceId,
                "run.plan_ready",
                {"planSummary": final_text},
            )
        await self.emit_step(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "step.completed",
            "compose_response",
            "调用本地智能体",
            "输出已生成。",
            {"charCount": len(final_text)},
        )
        await self.emit_state_changed(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "completed",
            "计划已完成" if params.mode == "plan" else "回答已完成",
        )
        await self.send_event(params.runId, params.sessionId, params.workspaceId, "run.completed")

    async def run_agent_mode(
        self,
        params: StartRunParams,
        deps: RuntimeDeps,
        prompt: str,
        model: Any,
        model_settings: dict[str, Any],
    ) -> None:
        await self.emit_state_changed(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "planning",
            "正在分析任务并生成执行提议",
        )
        await self.send_event(params.runId, params.sessionId, params.workspaceId, "run.planning_started")
        await self.emit_step(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "step.started",
            "agent_plan",
            "规划任务",
            "PydanticAI 正在生成可执行计划和文件改动提议。",
        )

        result = await STRUCTURED_AGENT.run(
            prompt,
            deps=deps,
            model=model,
            instructions=self.build_agent_instructions(params),
            model_settings=model_settings,
        )
        output = result.output
        assistant_reply = output.assistant_reply.strip()
        plan_summary = output.plan_summary.strip()
        proposal = output.proposed_actions[0] if output.proposed_actions else None
        if not proposal and assistant_reply:
            proposal = create_default_proposal(params, assistant_reply)

        if plan_summary:
            await self.send_event(
                params.runId,
                params.sessionId,
                params.workspaceId,
                "run.plan_ready",
                {"planSummary": plan_summary},
            )
        if assistant_reply:
            await self.send_event(
                params.runId,
                params.sessionId,
                params.workspaceId,
                "message.completed",
                {"content": assistant_reply, "role": "assistant"},
            )

        await self.emit_step(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "step.completed",
            "agent_plan",
            "规划任务",
            "已生成计划与候选改动。",
            {"hasProposal": bool(proposal)},
        )

        if not proposal:
            await self.emit_state_changed(
                params.runId,
                params.sessionId,
                params.workspaceId,
                "completed",
                assistant_reply or "任务已完成",
            )
            await self.send_event(params.runId, params.sessionId, params.workspaceId, "run.completed")
            return

        target_relative_path = sanitize_relative_path(proposal.path) or f"result-{datetime.now().strftime('%Y%m%d-%H%M%S')}.md"
        target = resolve_workspace_path(params.workspaceRoot, target_relative_path)
        overwrite = proposal.overwrite or target.exists()
        existing_preview = ""
        if overwrite and target.exists() and target.is_file():
            try:
                existing_preview = target.read_text("utf-8")[:1200]
            except (OSError, UnicodeDecodeError):
                existing_preview = ""

        tool_call_id = str(uuid4())
        self.pending_writes[params.runId] = PendingWriteProposal(
            run_id=params.runId,
            session_id=params.sessionId,
            workspace_id=params.workspaceId,
            workspace_root=params.workspaceRoot,
            tool_call_id=tool_call_id,
            target_relative_path=target_relative_path,
            content=proposal.content,
            summary=proposal.reason or "准备写入工作区文件",
            overwrite=overwrite,
            existing_preview=existing_preview,
        )
        await self.emit_state_changed(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "tool_pending",
            proposal.reason or "等待用户审批写入动作",
        )
        await self.send_event(
            params.runId,
            params.sessionId,
            params.workspaceId,
            "tool.proposed",
            {
                "toolCallId": tool_call_id,
                "actionType": "write_file",
                "summary": proposal.reason or "准备写入工作区文件",
                "target": target_relative_path,
                "overwrite": overwrite,
                "content": proposal.content,
                "contentPreview": proposal.content[:1600],
                "existingPreview": existing_preview,
            },
        )

    async def handle_tool_response(self, params: RespondToolParams) -> dict[str, Any]:
        proposal = self.pending_writes.get(params.runId)
        if not proposal or proposal.tool_call_id != params.toolCallId:
            raise ValueError("未找到待处理的工具提议")

        if params.decision == "reject":
            await self.send_event(
                proposal.run_id,
                proposal.session_id,
                proposal.workspace_id,
                "tool.rejected",
                {"toolCallId": proposal.tool_call_id, "actionType": "write_file"},
            )
            await self.emit_state_changed(
                proposal.run_id,
                proposal.session_id,
                proposal.workspace_id,
                "completed",
                "用户已拒绝写入动作",
            )
            await self.send_event(proposal.run_id, proposal.session_id, proposal.workspace_id, "run.completed")
            self.pending_writes.pop(params.runId, None)
            return {"ok": True}

        target_relative_path = sanitize_relative_path(params.targetRelativePath) or proposal.target_relative_path
        target = resolve_workspace_path(proposal.workspace_root, target_relative_path)
        await self.send_event(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "tool.approved",
            {
                "toolCallId": proposal.tool_call_id,
                "actionType": "write_file",
                "target": target_relative_path,
            },
        )
        await self.emit_state_changed(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "running",
            "正在写入工作区文件",
        )
        await self.emit_step(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "step.started",
            "write_file",
            "写入文件",
            f"写入 {target_relative_path}",
        )
        await self.send_event(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "tool.started",
            {
                "toolCallId": proposal.tool_call_id,
                "actionType": "write_file",
                "summary": proposal.summary,
                "target": target_relative_path,
            },
        )

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(proposal.content, "utf-8")
        except OSError as error:
            await self.send_event(
                proposal.run_id,
                proposal.session_id,
                proposal.workspace_id,
                "tool.failed",
                {
                    "toolCallId": proposal.tool_call_id,
                    "actionType": "write_file",
                    "target": target_relative_path,
                    "error": str(error),
                },
            )
            await self.send_event(
                proposal.run_id,
                proposal.session_id,
                proposal.workspace_id,
                "run.failed",
                {"error": str(error)},
            )
            self.pending_writes.pop(params.runId, None)
            raise

        artifact_id = str(uuid4())
        await self.send_event(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "artifact.created",
            {
                "artifactId": artifact_id,
                "artifactType": "file",
                "storageKind": "local",
                "pathOrRef": target_relative_path,
                "title": target.name,
            },
        )
        await self.send_event(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "tool.completed",
            {
                "toolCallId": proposal.tool_call_id,
                "actionType": "write_file",
                "summary": "文件写入完成",
                "target": target_relative_path,
                "artifactId": artifact_id,
            },
        )
        await self.emit_step(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "step.completed",
            "write_file",
            "写入文件",
            "文件已写入工作区。",
            {"target": target_relative_path, "artifactId": artifact_id},
        )
        await self.emit_state_changed(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "completed",
            "任务已完成并生成产物",
        )
        await self.send_event(
            proposal.run_id,
            proposal.session_id,
            proposal.workspace_id,
            "run.completed",
            {"artifactRefs": [target_relative_path]},
        )
        self.pending_writes.pop(params.runId, None)
        return {"ok": True}

    async def handle_cancel_run(self, run_id: str) -> dict[str, Any]:
        task = self.run_tasks.get(run_id)
        if task and not task.done():
            task.cancel()
        self.pending_writes.pop(run_id, None)
        return {"ok": True}

    async def handle_test_model(
        self,
        provider: ProviderConfig,
        model: ModelConfig,
        api_key: str | None,
    ) -> dict[str, Any]:
        try:
            built_model = build_model(provider, model, api_key)
            result = await MODEL_TEST_AGENT.run(
                "请只回复 OK",
                model=built_model,
                instructions="这是模型连通性测试。不要调用任何工具，只回复大写 OK。",
                model_settings={"temperature": 0},
            )
            return {
                "ok": True,
                "providerType": provider.apiType,
                "detail": str(result.output or "模型请求成功"),
            }
        except Exception as error:  # noqa: BLE001
            return {
                "ok": False,
                "providerType": provider.apiType,
                "detail": str(error),
            }

    @staticmethod
    def build_text_instructions(mode: str) -> str:
        if mode == "plan":
            return (
                "你是 Soul Desktop 的任务规划助手。优先输出目标、步骤、风险、建议产物。"
                "如需要更多上下文，可以使用读取工具，但不要生成最终文件改动。"
            )
        return (
            "你是 Soul Desktop 的本地共创智能体。输出要清晰、务实、适合非技术用户。"
            "当上下文不足时，可以使用工具读取工作区中的文本文件。"
        )

    @staticmethod
    def build_agent_instructions(params: StartRunParams) -> str:
        preferred_target = sanitize_relative_path(params.contextRefs[0]) if params.contextRefs else ""
        return "\n".join(
            [
                "你是 Soul Desktop 的本地智能体。",
                "必须返回结构化结果，输出包含 assistant_reply、plan_summary、proposed_actions。",
                "proposed_actions 只允许使用 write_file。",
                "若用户未明确指定目标文件，优先复用已选上下文文件；否则给出工作区根目录下的合理相对路径。",
                f"优先目标文件: {preferred_target or '未指定'}",
                "不要直接执行写入；生成文件提议后等待桌面端审批。",
            ]
        )


async def main() -> None:
    server = DesktopRuntimeServer()
    while True:
        try:
            line = await asyncio.to_thread(input)
        except EOFError:
            break
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except json.JSONDecodeError:
            continue
        asyncio.create_task(server.handle_request(request))


if __name__ == "__main__":
    asyncio.run(main())
