# Soul Desktop

> 状态：Not Started
> 来源：历史占位草稿迁移
> 说明：该主题尚未正式启动，当前仅保留占位，避免目录中出现无说明的空文件。

## 当前结论

- 桌面端尚未进入正式需求阶段
- 后续若启动，请先补齐 Draft 内容，再创建对应 Requirement

开始梳理客户端需求（desktop-001-soul-desktop-draft-legacy-20260306.md），1.0版本就在浏览器端访问。
目前的soul-ui定位是后台管理。我们需要一个好用的客户端。
这个客户端可以接入我们的soulstore-core，也可以直接本地接入大模型变成本地智能体。
核心的交互就是和智能体共创，方便的对workspace的文件进行管理和交互，共创过程。

## 核心需求

1. 远程智能体协作模式：接入我们已实现的openclaw实例，可在一个窗口聊天+文件管理，和智能体共创
2. 本地智能体协作模式：直接接入大模型，直接接入模型，和大模型直接进行聊天+文件管理（workspace），和大模型共创；本地智能体，可以选择注册成为一个shell，注入灵魂soul；也可以选择不注册，就是本地使用。
3. 技能和MCP管理：从soulstore-core拉取可用的技能
4. 用户登录、设置：个人信息、模型配置、接口配置
5. 长远需求，可以基于这个客户端开发非常厉害的专用skill，比如将这个客户端安装到一台已经有专业软件的电脑上，可以进行一些特定专业的工作，比如3d建模、视频渲染等等

## 参考项目
- https://github.com/bytedance/UI-TARS-desktop
- https://github.com/iOfficeAI/AionUi
- https://github.com/eigent-ai/eigent
- https://github.com/different-ai/openwork
- https://github.com/ComposioHQ/open-claude-cowork
- https://github.com/imjszhang/Deepseek-Cowork