---
id: sec-008-s3
title: bridge llm_output hook 短期跟进修改计划
type: plan
status: draft
track: sec
owner: damon
created: 2026-03-14
parent: sec-008
related_docs:
  - docs/plans/sec/sec-008-bridge-llm-hook-technical-note.md
  - docs/plans/sec/sec-008-token-diagnostics-collection-plan-v1.md
---

# bridge llm_output hook 短期跟进修改计划

bridge llm_output hook（SEC-008 Scheme E）已验证可用。本计划覆盖三个短期必要修改项。

---

## 修改 1：source_event_id 幂等性修复

### 问题

当前 `_handle_token_usage()` 中：

```python
source_event_id = f"llm-hook:{instance_id}:{run_id}" if run_id else None
```

`create_token_usage_record()` 内部做了幂等检查——如果 `source_event_id` 已存在则跳过插入、返回已有记录。

但一轮 agent 对话中，同一个 `run_id` 可能触发**多次** LLM 调用（初始回复 → tool call → 后续回复），每次都会触发 `llm_output` hook。由于它们共享同一个 `run_id`，生成的 `source_event_id` 完全相同，导致**第 2 次及以后的 LLM 调用 usage 被幂等检查静默丢弃**。

### 修改方案

在 plugin 侧给每次 hook 调用加上单调递增的序号，使 `source_event_id` 在同一 `run_id` 内也唯一。

#### Plugin 侧（soul-bridge-plugin/src/index.ts）

在 `createPlugin()` 闭包中维护一个计数器：

```typescript
function createPlugin() {
  let service: BridgeService | null = null;
  let hookSeq = 0;  // ← 新增

  // ... 在 hook handler 中：
  const frame = {
    type: 'event',
    event: 'token.usage',
    payload: {
      runId: e.runId ?? null,
      seq: ++hookSeq,          // ← 新增
      sessionKey: c.sessionKey ?? 'default',
      // ...
    },
  };
```

#### Core 侧（bridge_event_handler.py）

```python
seq = payload.get("seq", 0)
source_event_id = f"llm-hook:{instance_id}:{run_id}:{seq}" if run_id else None
```

#### 验证方式

发送一条需要 tool use 的消息（会产生多次 LLM 调用），检查 `token_usages` 表中 `source_type='bridge_llm_hook'` 的记录数是否等于实际 LLM 调用次数。

---

## 修改 2：清理 _finalize_agent_run 中的 legacy usage 死代码

### 问题

`_finalize_agent_run()` 第 302-331 行（`# 写入 Token 用量记录（F7-15集成）`）尝试从 `data.get("usage")` 中提取 token 用量并调用 `record_token_usage()`。经实验确认 `lifecycle end` 事件的 `data` 仅包含 `{phase: "end", endedAt: ...}`，**永远没有 usage 字段**。

这段代码是死代码，永远走 `else` 分支（只做 reservation 释放）。保留它会造成以下问题：
1. 读者误以为这是一条有效的 usage 记录路径
2. 如果 OpenClaw 未来在 lifecycle end 中添加 usage 字段，会与 `llm_output` hook 产生**重复记账**

### 修改方案

移除 usage 记录分支，只保留 reservation 释放逻辑。

#### 修改前（bridge_event_handler.py `_finalize_agent_run`）

```python
    # 写入 Token 用量记录（F7-15集成）
    usage = data.get("usage") or {}
    if isinstance(usage, dict) and (usage.get("inputTokens") or usage.get("promptTokens")):
        prompt = usage.get("inputTokens") or ...
        ...
        await record_token_usage(...)
    else:
        user_id, _ = await quota_svc.resolve_chat_owner(...)
        await quota_svc.release_oldest_matching_reservation(...)
    await db.commit()
```

#### 修改后

```python
    # Token 用量由 llm_output hook (token.usage event) 负责记录。
    # lifecycle end 事件不携带 usage，仅释放 reservation。
    user_id, _ = await quota_svc.resolve_chat_owner(
        db,
        instance_id=uuid.UUID(instance_id),
        session_key=session_key,
        run_id=run_id,
    )
    await quota_svc.release_oldest_matching_reservation(
        db,
        user_id=user_id,
        source_type="bridge_llm_hook",
        instance_id=uuid.UUID(instance_id),
        session_key=session_key,
        run_id=run_id,
        reason=reason,
    )
    await db.commit()
```

**注意**：`source_type` 从 `"legacy_bridge"` 改为 `"bridge_llm_hook"`，与新方案的 reservation 创建保持一致（见修改 3）。

#### 附带清理

`_finalize_agent_run()` 中 `save_agent_run()` 的 `usage_json=data.get("usage")` 参数也始终为空，但不需要移除——`save_agent_run` 设计上就允许 `usage_json=None`，字段保留不影响正确性。

#### 影响范围

仅 `bridge_event_handler.py` 内部逻辑，不影响任何 API 接口或 bridge 协议。

---

## 修改 3：chat.send 接入配额预检

### 问题

当前 `app/api/chat.py` 的 `send_message()` 在发送 bridge 请求之前没有调用 `reserve_user_quota()`。导致：
1. 即使用户已超过月度 token 额度，仍然可以无限制地发送聊天消息
2. token usage 虽然通过 `llm_output` hook 记录了，但没有对应的 reservation 可以 settle
3. 前端的额度超限提示无法触发

### 修改方案

在 `send_message()` 中，bridge 发送之前加入配额预检，bridge 响应失败时释放 reservation。

#### 修改位置（app/api/chat.py `send_message`）

在第 109 行（`session_registry.register(...)` 之后）插入配额预检逻辑：

```python
from app.services import token_governance_service as quota_svc

# --- 配额预检（SEC-008）---
try:
    reservation, quota_summary = await quota_svc.reserve_user_quota(
        db,
        user_id=current_user.id,
        org_id=current_user.org_id,
        source_type="bridge_llm_hook",
        source_request_id=request_id,
        instance_id=instance.id,
        session_key=session_key,
    )
except quota_svc.QuotaLimitExceededError as exc:
    raise HTTPException(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        detail={
            "message": "Token quota exceeded",
            "used": exc.summary.used_tokens,
            "budget": exc.summary.monthly_budget_tokens,
            "reset_at": exc.summary.period_end.isoformat(),
        },
    )
```

#### 注意事项

**1. request_id 引用顺序**

当前 `request_id` 在第 164 行才生成（`f"chat-{uuid.uuid4().hex[:8]}"`），但配额预检需要在此之前执行。需要将 `request_id` 生成提前到预检之前。

**2. source_type 一致性**

reservation 的 `source_type` 必须与 `_handle_token_usage()` 中 `record_token_usage()` 使用的 `source_type` 一致（都是 `"bridge_llm_hook"`），否则后续 settlement 无法匹配。

同理，修改 2 中 `_finalize_agent_run()` 释放 reservation 时也需要使用 `source_type="bridge_llm_hook"`。

**3. 失败时释放 reservation**

如果 bridge 发送失败（timeout 或 error），需要释放已创建的 reservation。在 `_raise_for_bridge_response()` 抛出异常前：

```python
try:
    response_frame = await bridge_pool.send_and_wait(instance_id_str, req_frame, timeout=8.0)
    _raise_for_bridge_response(
        response_frame,
        timeout_detail="Failed to send message to instance",
        rejected_detail="Instance rejected chat request",
    )
except HTTPException:
    if reservation:
        await quota_svc.release_reservation_by_request_id(
            db, source_request_id=request_id, reason="bridge_send_failed"
        )
        await db.commit()
    raise
```

**4. is_unlimited 场景**

`reserve_user_quota()` 在用户无配额限制（`is_unlimited=True`）时返回 `(None, summary)`，不创建 reservation。后续释放逻辑中需要判断 `reservation is not None`。

**5. model / provider 信息**

预检时用户可能通过 `body.model` 指定了模型，但 provider 信息在预检阶段不可用（provider 由 OpenClaw 根据模型配置决定）。预检时 `provider=None, model=body.model` 即可。

#### 完整修改后的 send_message

```python
@router.post("/send", response_model=ChatSendResponse)
async def send_message(
    body: ChatSendRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """发送用户消息到 OpenClaw 实例。"""
    scoped_org_id = org_scope(current_user)
    scoped_owner_id = owner_scope(current_user)
    instance = await oc_svc.get_openclaw_instance(
        db,
        body.instance_id,
        org_id=scoped_org_id,
        owner_id=scoped_owner_id,
    )
    if not instance:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Instance not found")

    instance_id_str = str(instance.id)
    if not bridge_pool.is_connected(instance_id_str):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Instance bridge is offline",
        )

    if body.model:
        instance_models = await model_svc.get_instance_models(db, instance.id)
        allowed_models = {ref.full_name for ref in derive_instance_runtime_model_refs(instance_models)}
        if allowed_models and body.model not in allowed_models:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected model is not enabled for this instance",
            )

    session_key = body.session_key or f"session-{uuid.uuid4().hex[:12]}"
    request_id = f"chat-{uuid.uuid4().hex[:8]}"    # ← 提前生成

    session = await chat_service.ensure_session(
        db,
        instance_id=instance.id,
        session_key=session_key,
        owner_id=current_user.id,
    )
    if not session:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")

    session_registry.register(instance_id_str, session_key, current_user.id)

    # --- SEC-008: 配额预检 ---
    reservation = None
    try:
        reservation, _ = await quota_svc.reserve_user_quota(
            db,
            user_id=current_user.id,
            org_id=current_user.org_id,
            source_type="bridge_llm_hook",
            source_request_id=request_id,
            instance_id=instance.id,
            session_key=session_key,
            model=body.model,
        )
    except quota_svc.QuotaLimitExceededError as exc:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "message": "Token quota exceeded",
                "used": exc.summary.used_tokens,
                "budget": exc.summary.monthly_budget_tokens,
                "reset_at": exc.summary.period_end.isoformat(),
            },
        )

    # ... 构造附件 metadata、持久化 user message、model patch ...

    req_frame = {
        "type": "req",
        "id": request_id,
        "method": "chat.send",
        "params": { "message": ai_message, "sessionKey": session_key, ... },
    }

    try:
        response_frame = await bridge_pool.send_and_wait(instance_id_str, req_frame, timeout=8.0)
        _raise_for_bridge_response(
            response_frame,
            timeout_detail="Failed to send message to instance",
            rejected_detail="Instance rejected chat request",
        )
    except HTTPException:
        # 发送失败，释放预留额度
        if reservation:
            await quota_svc.release_reservation_by_request_id(
                db, source_request_id=request_id, reason="bridge_send_failed"
            )
            await db.commit()
        raise

    return ChatSendResponse(message_id=user_msg.id, session_key=session_key)
```

---

## 实施顺序

三个修改相互独立，可并行实施，但建议以下顺序（由简到复杂）：

1. **修改 1（幂等性）** — 最小改动，plugin + core 各改一行
2. **修改 2（清理死代码）** — 仅改 bridge_event_handler.py，删除代码
3. **修改 3（配额预检）** — 改动最大，涉及 chat.py 流程重排

## 验证计划

| 修改 | 验证方式 |
|------|----------|
| 1 | 发一条触发 tool use 的消息，检查 `token_usages` 中 `bridge_llm_hook` 记录数 = LLM 调用次数 |
| 2 | 发一条普通消息，确认无报错、agent_runs 表正常记录、reservation 正常释放 |
| 3a | 正常发消息，确认 `user_token_reservations` 中出现 reservation 记录 |
| 3b | 将用户额度设为极小值，确认发消息返回 429 |
| 3c | 模拟 bridge 发送失败（如断开 bridge 连接），确认 reservation 被释放 |
