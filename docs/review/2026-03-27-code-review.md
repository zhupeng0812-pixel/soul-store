# 代码评审报告（2026-03-27）

## 结论

共发现 **3 条高优先级风险**，其中 2 条为已知 XSS 类问题的扩展点，1 条为后端高风险能力边界问题。建议优先修复并补齐回归用例后再发布。

---

## 关键问题

### 1) High｜前端 Markdown 渲染仍存在 XSS 入口（聊天/Playground 已有，Desktop 未入覆盖）

- `soul-ui/src/views/chat/ChatView.vue`：`renderMarkdown` 直接 `marked.parse`（`ChatView.vue:379`）后返回 HTML，消息与 streaming 均 `v-html` 直接挂载（`ChatView.vue:1757,1816`）。
- `soul-ui/src/views/playground/PlaygroundView.vue`：同样 `marked.parse` 后 `v-html`，包含对消息和 streaming 的直接注入（`PlaygroundView.vue:514,718,740,843,863`）。
- `soul-ui/src/views/skills/SkillDetail.vue`：`skill_content_snapshot`/`skill_content` 直接 `marked.parse` 后 `v-html`（`SkillDetail.vue:94-99,323`）。
- `soul-desktop/src/desktop/utils/markdown-preview.ts`：markdown-it 启用 `html: true`，无 sanitize（`markdown-preview.ts:180-182,203-211`）；`DesktopRemoteAssistantPanel.vue` 直接 `v-html` 渲染（`DesktopRemoteAssistantPanel.vue:1144-1147,4464,4606`）。

**问题**: assistant/skill 内容可携带 HTML/事件属性（或危险协议的链接）到页面 DOM。对聊天消息、skill 内容这类多来源内容尤其危险，存在持久化/反射型 XSS 风险。

**与现状关联**: `docs/issues/iss-018-soul-ui-markdown-xss-chat-playground-20260321.md` 与 `docs/issues/iss-019-soul-ui-skilldetail-markdown-xss-20260321.md` 已记录前两类问题，但本次审查确认 Desktop 端 remote assistant 也共享同样风险。

**修复建议**:
1. 在 `renderMarkdown` 前统一接入 `DOMPurify.sanitize`。
2. Desktop 与 Web 端共用统一安全 Markdown 渲染器（禁用危险标签与事件属性）。
3. 对 `javascript:`、`data:` 等不安全 URL 策略加固。
4. 新增回归测试覆盖 `<img onerror=...>`、`<a href="javascript:...">`、`style`/`iframe` 等场景。

---

### 2) High｜`ecs_ssh_exec` 接口允许认证用户执行任意 shell 命令（含本地执行分支）

- API 入口：`soulstore-core/app/api/ecs.py:215-234` 接受 `command`（max_length=4096）并透传。
- `ssh_service.execute_command` 调用 `_run_local_command`/远端 `conn.run`：
  - 本地路径：`_run_local_command` 使用 `create_subprocess_shell` 调 `_wrap_login_shell(command)`（`ssh_service.py:106-118,112`）。
  - 远端也以 `bash -l -c` 包裹命令（`_wrap_login_shell:89-95, _execute_command:250-264`）。
- Schema 仅约束长度/超时（`SshExecRequest`），未见 allowlist。

**问题**: 这是一个高权限“任意命令执行”通道。若权限颗粒度设计存在偏差（如 `ecs:exec` 覆盖过宽），可导致服务器本地/远端主机任意命令执行。

**修复建议**:
1. 明确该能力仅保留给强制认证管理员，并校验最小权限。
2. 引入命令白名单（如仅允许受控子命令）或最小化接口用途。
3. 对本地执行分支增加工作目录白名单与拒绝危险字符。
4. 增加审计日志（command、caller、ecs_id、working_directory）与告警。

---

### 3) Medium｜v-html 使用集中，缺少统一安全层

- `soul-ui` 与 `soul-desktop` 均有 Markdown/HTML 注入点，不同实现重复。

**问题**: 风险不止是单点遗漏，统一性不足会导致新页面重复引入同类缺陷。

**修复建议**:
1. 抽离安全 Markdown 渲染 utility（`renderSafeHtml`），禁止再次出现裸 `v-html` + raw `marked.parse`。
2. 对代码评审门禁加上「不得新增未 sanitize 的 `v-html`」规则。

---

## 验证与测试缺口

- 当前仓库已缺少前端 XSS 回归测试（尤其是 remote assistant 路径）。
- 未见针对 `ecs_ssh_exec` 的命令白名单/防护测试。

