# 进度记录（progress）

## 当前状态
- 任务状态：`in_progress`
- 当前步骤：`4 / 4`
- 更新时间：`2026-03-25 16:47:18`

## 已完成
- 已完成 `desktop-022` 设计文档：
  - `desktop-only virtual skill + per-turn capability injection`
  - `browser.open` 结构化动作协议
  - Browser Pane 复用与工作区状态持久化策略
- 已完成远程聊天发送链路协议注入：
  - desktop `sendChatMessage` 默认附带 `client_capabilities`
  - `desktop_browser_open` 作为 desktop-only virtual skill 每轮注入
  - core 会持久化 `client_capabilities` 到 `metadata_json`
  - core 会把 capability prompt 注入发往 bridge 的每轮 `chat.send`
- 已完成最小协议回归：
  - desktop 侧静态测试覆盖 `client_capabilities` 注入
  - core 侧完成 schema / prompt 注入的定向脚本验证
  - `py_compile` 与 `node --check` 已通过
- 已完成 Step 4：
  - assistant 消息区支持解析 `browser.open` 结构化动作
  - assistant 消息区渲染“在内置浏览器打开 / 复制链接”动作卡
  - 新增工作区级 `browser open request` 事件
  - workbench 已接入 Browser Pane 打开链路：
    - `chat -> split + browser`
    - `split -> split + browser`
    - `file -> file + browser`
  - 已完成 Step 4 定向静态回归：
    - `browser-quote-flow.test.mjs`
    - `remote-chat-composer.test.mjs`

## 当前进行中
- 同步任务进度文档
- 等待真实 Desktop 手工联调

## 下一步
- 在真实 Desktop 中联调：
  - assistant 输出 `browser.open` JSON 时是否出现动作卡
  - 点击动作卡后 Browser Pane 是否正确打开
  - `chat / split / file` 三种模式下的切换行为是否符合预期
