# Phase 4 测试报告

> 测试日期：2026-03-01
> 测试范围：Phase 4 全部需求（D1-D6 + L6）

---

## 一、自动测试结果

### 测试执行：40/40 通过 ✅

#### 1. deploy_service.py 功能验证（18项）

| # | 检查项 | 结果 |
|---|--------|------|
| 1 | SOUL_FIELD_FILE_MAP 定义 | ✅ PASS |
| 2 | `_inject_soul_to_workspace` 函数存在 | ✅ PASS |
| 3 | `sync_soul_to_instances` 函数存在 | ✅ PASS |
| 4 | 导入 soul_service | ✅ PASS |
| 5 | SOUL.md 映射 | ✅ PASS |
| 6 | IDENTITY.md 映射 | ✅ PASS |
| 7 | USER.md 映射 | ✅ PASS |
| 8 | AGENTS.md 映射 | ✅ PASS |
| 9 | BOOTSTRAP.md 映射 | ✅ PASS |
| 10 | TOOLS.md 映射 | ✅ PASS |
| 11 | HEARTBEAT.md 映射 | ✅ PASS |
| 12 | MEMORY.md 映射 | ✅ PASS |
| 13 | openclaw.json 只读挂载 (`:ro`) | ✅ PASS |
| 14 | 容器 CPU 限制 | ✅ PASS |
| 15 | 容器内存限制 (2G) | ✅ PASS |
| 16 | deploy_instance 调用灵魂注入 | ✅ PASS |
| 17 | 同步检查 deploy_status==online | ✅ PASS |
| 18 | chown 权限修复 | ✅ PASS |

#### 2. souls.py API 同步触发验证（3项）

| # | 检查项 | 结果 |
|---|--------|------|
| 19 | 导入 deploy_service | ✅ PASS |
| 20 | PUT 接口调用 sync_soul_to_instances | ✅ PASS |
| 21 | PATCH 接口调用 sync_soul_to_instances | ✅ PASS |

#### 3. seed.py 模板验证（11项）

| # | 检查项 | 结果 |
|---|--------|------|
| 22 | ROLE_TEMPLATES 列表定义 | ✅ PASS |
| 23 | ensure_role_templates 函数 | ✅ PASS |
| 24 | main() 调用 ensure_role_templates | ✅ PASS |
| 25 | 角色模板：产品经理 | ✅ PASS |
| 26 | 角色模板：软件工程师 | ✅ PASS |
| 27 | 角色模板：测试工程师 | ✅ PASS |
| 28 | 角色模板：公司CEO | ✅ PASS |
| 29 | 角色模板：财务专家 | ✅ PASS |
| 30 | 角色模板：市场营销经理 | ✅ PASS |
| 31 | 角色模板：数据分析师 | ✅ PASS |
| 32 | 角色模板：UI/UX 设计师 | ✅ PASS |

#### 4. .env.example 配置验证（8项）

| # | 检查项 | 结果 |
|---|--------|------|
| 33 | DATABASE_URL | ✅ PASS |
| 34 | JWT_SECRET | ✅ PASS |
| 35 | SUPERADMIN_USERNAME | ✅ PASS |
| 36 | SUPERADMIN_PASSWORD | ✅ PASS |
| 37 | BRIDGE_WS_URL | ✅ PASS |
| 38 | BRIDGE_WS_URL_PUBLIC | ✅ PASS |
| 39 | PLUGIN_DIR | ✅ PASS |
| 40 | ECS_CREDENTIAL_ENCRYPTION_KEY | ✅ PASS |

---

## 二、手动测试建议

以下测试需要运行中的 Core 和 ECS 环境，无法自动化验证。

### M1：种子数据初始化（高优先级）⭐

**前提**：数据库已迁移（`uv run alembic upgrade head`，建议包含 006 以加唯一约束）

**步骤**：
1. 执行 `cd soulstore-core && uv run python -m seeds.seed`
2. 验证输出包含 8 个角色模板的创建日志（若已存在会打印 "already exists"）
3. 登录 UI → 灵魂 → 创建灵魂
4. 验证模板选择页面**仅显示 9 个模板**（1 个 default + 8 个角色，无重复）
5. 模板按分类（business/engineering/creative）分组
6. 选择「产品经理」模板创建灵魂，验证内容自动填充

**验证要点**：
- [ ] 8 个角色模板全部创建成功，且列表中无重复（如仅一个「💻 软件工程师」）
- [ ] UI 模板列表分类正确
- [ ] 每个模板内容丰富（soul/identity/user/agents/bootstrap/tools/heartbeat 均有内容）
- [ ] 重复执行 seed 不报错（幂等）

**若曾出现重复内置模板**：seed 会在第一步执行内置模板去重（同名只保留一条），再执行一次 `uv run python -m seeds.seed` 即可修复；并请执行 `uv run alembic upgrade head` 以应用 006 迁移，从数据库层面禁止再次产生重复。

---

### M2：灵魂同步 - 部署时注入（高优先级）⭐

**前提**：已创建带灵魂的 OpenClaw 实例

**步骤**：
1. 确保实例已绑定 Soul（创建时选择灵魂）
2. 部署实例
3. SSH 到 ECS，检查 workspace 目录：
   ```bash
   ls -la /opt/soulstore/instances/{instance_id}/workspace/
   ```
4. 验证 `SOUL.md`、`IDENTITY.md`、`USER.md` 等文件存在且内容正确
5. 与 AI 聊天，验证 AI 按灵魂人格回复

**验证要点**：
- [ ] workspace 目录下有对应的 .md 文件
- [ ] 文件内容与 Soul 数据库记录一致
- [ ] 空内容字段不生成对应文件
- [ ] AI 的回复风格符合灵魂定义

---

### M3：灵魂同步 - 编辑后触发同步（高优先级）⭐

**前提**：有一个在线（online）的 OpenClaw 实例

**步骤**：
1. 编辑该实例绑定的 Soul（修改 identity 或 soul 字段）
2. 保存（PUT 或 PATCH）
3. SSH 检查 workspace 文件是否更新
4. 与 AI 聊天，观察行为是否反映新的灵魂内容

**验证要点**：
- [ ] 保存后 workspace 文件自动更新
- [ ] 仅更新在线实例，停止的实例不受影响
- [ ] AI 后续对话反映新人格

---

### M4：openclaw.json 只读验证（中优先级）

**前提**：已部署 OpenClaw 实例

**步骤**：
1. 进入容器：`docker exec -it openclaw-{short_id} sh`
2. 尝试修改配置：`echo "test" >> /home/node/.openclaw/openclaw.json`
3. 预期结果：写入失败（Read-only file system）
4. 验证 workspace 仍可写：`echo "test" > /home/node/.openclaw/workspace/test.txt`

**验证要点**：
- [ ] openclaw.json 不可写
- [ ] workspace 目录仍可读写
- [ ] OpenClaw 正常启动并运行

---

### M5：容器资源限制验证（低优先级）

**步骤**：
1. 部署实例后检查 docker-compose.yml 生成内容
2. 验证包含 `deploy.resources.limits`
3. 运行 `docker inspect openclaw-{short_id}` 检查实际限制

**验证要点**：
- [ ] CPU 限制为 2.0
- [ ] 内存限制为 2G (2147483648 bytes)

---

### M6：.env.example 可用性（低优先级）

**步骤**：
1. 复制 `.env.example` 为 `.env`
2. 修改 DATABASE_URL 和 JWT_SECRET
3. 启动 Core，验证使用 .env 中的配置

**验证要点**：
- [ ] Core 使用 .env 配置启动
- [ ] 所有配置项注释清晰

---

## 三、总结

| 类别 | 数量 | 状态 |
|------|------|------|
| 自动测试 | 40 | 全部通过 ✅ |
| 手动测试 | 6 | 待执行 |

### 改动清单

| 文件 | 变更类型 | 说明 |
|------|----------|------|
| `deploy_service.py` | 新增+修改 | Soul 注入/同步、只读挂载、资源限制 |
| `souls.py` (API) | 修改 | PUT/PATCH 触发灵魂同步 |
| `seed.py` | 新增 | 8 个角色模板数据 |
| `.env.example` | 新增 | 环境变量配置模板 |
| `../plans/legacy-phase-4-deploy-and-soul-sync-plan.md` | 新增 | Phase 4 规划文档 |
