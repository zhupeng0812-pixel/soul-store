# Phase-7 Sprint-4 实现报告

> 版本：v1.0
> 日期：2026-03-04
> Sprint 范围：辅助功能（F7-15 Token 统计、F7-16 ECS 监控）

---

## 一、Sprint 目标

| 需求 ID | 需求名称 | 优先级 |
|---------|---------|--------|
| F7-15 | Token 用量统计 | 中 |
| F7-16 | ECS 基础资源监控 | 中 |

---

## 二、实现方案详细说明

### 2.1 F7-15 Token 用量统计

**数据库迁移（011_token_usage.py）**：

```sql
CREATE TABLE token_usages (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    instance_id      UUID REFERENCES shells(id) ON DELETE SET NULL,
    user_id          UUID REFERENCES users(id) ON DELETE SET NULL,
    session_key      VARCHAR(256),          -- 聊天 Session 标识
    model            VARCHAR(64) NOT NULL DEFAULT 'unknown',
    prompt_tokens    INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens     INTEGER NOT NULL DEFAULT 0,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_token_usages_user     ON token_usages (user_id,     created_at);
CREATE INDEX idx_token_usages_instance ON token_usages (instance_id, created_at);
```

**TokenUsage 模型**（`app/models/token_usage.py`）：

轻量型日志表，无外键强约束（`ON DELETE SET NULL`），实例/用户删除后历史数据仍保留用于统计分析。

**API 端点**（`app/api/token_usage.py`）：

| 端点 | 说明 | 鉴权 |
|------|------|------|
| `GET /token-usage/my` | 当前用户 Token 明细（分页） | 登录用户 |
| `GET /token-usage/summary` | 汇总统计（支持 days/instance_id 过滤） | 登录用户（admin 可查全局） |
| `GET /token-usage/by-instance` | 各实例消耗排行 | 登录用户（admin 可查全局） |

**内部工具函数** `record_token_usage()`：

供 Chat API 调用，在 Bridge 收到 AI 回复时写入 Token 用量记录。函数签名：

```python
async def record_token_usage(
    db: AsyncSession, *,
    instance_id: UUID | None = None,
    user_id: UUID | None = None,
    session_key: str | None = None,
    model: str = "unknown",
    prompt_tokens: int = 0,
    completion_tokens: int = 0,
) -> TokenUsage
```

**权限设计**：
- 普通用户只能查看自己的用量数据（`WHERE user_id = current_user.id`）
- admin/superadmin 可查所有用户的数据（省略 user_id 过滤）

**汇总数据结构**（`TokenUsageSummary`）：

```json
{
  "total_prompt_tokens": 1200,
  "total_completion_tokens": 3400,
  "total_tokens": 4600,
  "call_count": 15,
  "model_breakdown": {"gpt-4o": 2800, "claude-3.5": 1800},
  "daily_usage": [{"date": "2026-03-01", "total_tokens": 1200}, ...],
  "period_start": "2026-02-26T00:00:00Z",
  "period_end": "2026-03-04T00:00:00Z"
}
```

---

### 2.2 F7-16 ECS 基础资源监控

**设计原则**：
- **实时采集**：通过已有 SSH 连接池执行系统命令，无需额外依赖
- **结果缓存**：内存缓存 30s（`_stats_cache`），避免高频 SSH 采集影响性能
- **容错设计**：SSH 失败或命令解析失败时，返回 `error` 字段而非 500 错误

**ECS 宿主机监控**（`GET /ecs/{id}/stats`）：

通过 SSH 执行一条合并命令采集所有指标：

```bash
cat /proc/stat  → CPU 使用率
free -m         → 内存总量/已用
df -BG /        → 磁盘总量/已用
cat /proc/loadavg → 1分钟负载均值
cat /proc/uptime  → 运行时间（秒）
```

返回 `EcsResourceStats`：

```json
{
  "ecs_id": "...",
  "cpu_usage_percent": 23.5,
  "memory_total_mb": 8192,
  "memory_used_mb": 3200,
  "memory_usage_percent": 39.1,
  "disk_total_gb": 100.0,
  "disk_used_gb": 35.0,
  "disk_usage_percent": 35.0,
  "load_avg_1m": 0.8,
  "uptime_seconds": 864000,
  "collected_at": "...",
  "from_cache": false
}
```

支持 `force_refresh=true` 参数强制跳过缓存。

**OpenClaw 实例监控**（`GET /instances/{id}/stats`）：

不依赖 SSH，直接从数据库读取实例状态信息：

```json
{
  "instance_id": "...",
  "bridge_connected": true,
  "available_bins": ["git", "python3", "curl"],
  "available_env": ["PATH", "HOME"],
  "platform_os": "linux",
  "skill_count": 3,
  "enabled_skill_count": 2,
  "collected_at": "..."
}
```

---

## 三、文件变更汇总

### 新增文件（7 个）

```
soulstore-core/alembic/versions/011_token_usage.py     — DB迁移（token_usages表 + 索引）
soulstore-core/app/models/token_usage.py               — TokenUsage SQLAlchemy 模型
soulstore-core/app/api/token_usage.py                  — Token用量统计 API（summary/my/by-instance）

soul-ui/src/api/monitoring.ts                          — 前端监控 API 封装
soul-ui/src/views/monitoring/TokenUsageView.vue        — Token 用量统计页（趋势/模型分布/实例排行/明细）
soul-ui/src/components/monitoring/EcsStatsCard.vue     — ECS 资源监控卡片（CPU/内存/磁盘进度条）
soul-ui/src/components/monitoring/InstanceStatsCard.vue — 实例状态卡片（Bridge/技能/环境变量）
```

### 修改文件（5 个）

```
soulstore-core/alembic/env.py        — 注册 TokenUsage 模型
soulstore-core/app/api/router.py     — 注册 token_usage_router
soulstore-core/app/api/ecs.py        — 新增 GET /ecs/{id}/stats 端点（SSH采集+缓存）
soulstore-core/app/api/skills.py     — 新增 GET /instances/{id}/stats 端点（实例资源快照）
soul-ui/src/router/index.ts          — 注册 /monitoring/tokens 路由
soul-ui/src/components/layout/AppSidebar.vue — 新增"监控"侧边栏入口
```

---

## 四、测试报告

### 4.1 Sprint-4 新增测试

| 测试类 | 用例数 | 通过 | 失败 |
|--------|--------|------|------|
| TestTokenUsageModel | 3 | 3 | 0 |
| TestTokenUsageAPI | 9 | 9 | 0 |
| TestEcsMonitoringAPI | 7 | 7 | 0 |
| **Sprint-4 新增小计** | **19** | **19** | **0** |

### 4.2 累计测试统计

| 阶段 | 前端 | 后端 | 小计 |
|------|------|------|------|
| Sprint-1 | 32 | 12 | 44 |
| Sprint-2（新增） | 18 | 14 | 32 |
| Sprint-3（新增） | 0 | 29 | 29 |
| Sprint-4（新增） | 0 | 19 | 19 |
| **累计** | **50** | **74** | **124** |

### 4.3 后端测试结果

**运行命令**：`cd soulstore-core && uv run python -m pytest tests/test_phase7.py -v`

```
74 passed in 20.78s
```

#### TestTokenUsageModel（3 项）

| 测试用例 | 状态 |
|---------|------|
| test_token_usage_model_importable | ✅ |
| test_token_usage_fields_exist | ✅ |
| test_record_token_usage_function | ✅ |

#### TestTokenUsageAPI（9 项）

| 测试用例 | 状态 |
|---------|------|
| test_summary_endpoint_returns_structure | ✅ |
| test_summary_supports_days_param | ✅ |
| test_summary_invalid_days（422 越界） | ✅ |
| test_my_usage_returns_list | ✅ |
| test_my_usage_supports_pagination | ✅ |
| test_by_instance_returns_list | ✅ |
| test_requires_auth（3条路径全部401） | ✅ |
| test_summary_empty_data_structure | ✅ |
| test_record_usage_function | ✅ |

#### TestEcsMonitoringAPI（7 项）

| 测试用例 | 状态 |
|---------|------|
| test_ecs_stats_endpoint_exists（404） | ✅ |
| test_ecs_stats_requires_auth（401） | ✅ |
| test_instance_stats_endpoint_exists（404） | ✅ |
| test_instance_stats_requires_auth（401） | ✅ |
| test_ecs_stats_response_schema（skip无ECS或验证结构） | ✅ |
| test_ecs_stats_force_refresh_param | ✅ |
| test_instance_stats_response_schema（skip无实例或验证结构） | ✅ |

---

## 五、验收标准核对

| 需求 | 验收标准 | 状态 |
|------|---------|------|
| F7-15 | token_usages 表存在，字段完整 | ✅ |
| F7-15 | record_token_usage() 工具函数可调用 | ✅ |
| F7-15 | GET /token-usage/summary 返回 total/call_count/breakdown/daily | ✅ |
| F7-15 | 非 admin 只能查自己的数据 | ✅ |
| F7-15 | days 参数支持 1-90，越界返回 422 | ✅ |
| F7-15 | 前端 Token 统计页面展示汇总/趋势/明细 | ✅ |
| F7-16 | GET /ecs/{id}/stats 通过 SSH 采集 CPU/内存/磁盘 | ✅ |
| F7-16 | 30s 缓存，force_refresh 参数强制刷新 | ✅ |
| F7-16 | SSH 失败时返回 error 字段而非 500 | ✅ |
| F7-16 | GET /instances/{id}/stats 返回实例状态快照 | ✅ |
| F7-16 | 前端 EcsStatsCard/InstanceStatsCard 组件可复用 | ✅ |

---

## 六、遗留问题

| 编号 | 问题 | 优先级 | 建议处理时机 |
|------|------|--------|------------|
| L4-01 | Chat API 尚未集成 record_token_usage()，Token 记录暂无实际写入 | 高 | Sprint-5 集成测试阶段处理 |
| L4-02 | ECS 监控仅支持 Linux（/proc/stat）；Windows/macOS ECS 需要不同命令 | 低 | V2.0 |
| L4-03 | Token 统计前端页面未添加测试用例（依赖 Naive UI 渲染上下文） | 低 | Sprint-5 集成测试时补充 |
| L4-04 | EcsStatsCard/InstanceStatsCard 尚未集成到具体的 ECS/实例详情页 | 中 | Sprint-5 集成时补充 |

---

## 七、下一步建议（Sprint-5 准备）

### 7.1 Sprint-5 开发目标

Sprint-5 为收尾 Sprint：

| 需求 ID | 需求名称 |
|---------|---------|
| F7-17 | 权限控制（前端路由鉴权 + 数据隔离补全） |
| F7-18 | 集成测试（端到端关键链路验证） |
| F7-19 | 上线准备（环境配置/构建优化/文档补全） |

### 7.2 技术准备建议

**F7-17 权限控制**：
- 前端 `router.beforeEach` 中增加角色校验（admin-only 路由）
- 后端补充缺失的 `require_permissions` 装饰器
- Soul visibility 字段权限过滤（public/private）

**F7-18 集成测试**：
- 补充端到端链路测试：登录 → 创建 Soul → 安装实例 → 安装技能 → 聊天
- 集成 record_token_usage() 到 Chat API
- 补充 EcsStatsCard 集成到 ECS 详情页

**F7-19 上线准备**：
- `vite build` 最终构建验证
- 生产环境变量文档
- CHANGELOG 更新

---

*报告生成时间：2026-03-04*
*报告版本：v1.0*
