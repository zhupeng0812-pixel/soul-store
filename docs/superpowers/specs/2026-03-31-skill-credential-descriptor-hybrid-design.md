# Skill 凭证 Descriptor 折中方案设计

## 1. 背景

当前 skill 的 API key / token 依赖仍然主要通过 `requires_env` 表达。  
这条链路已经能工作，但产品语义较弱：

- 用户只能看到环境变量名
- 前端难以提供更好的字段说明和帮助链接
- 复杂场景下难以表达“同组任一满足”等凭证需求

同时，现有 Core 已经有稳定的实例级 secret env 能力，部署时也已经通过 `runtime.env` 注入运行时。

因此本次不推翻底座，而采用折中方案。

## 2. 目标

- 允许 skill 元数据声明结构化 `credential descriptor`
- Desktop 技能详情抽屉优先按 descriptor 渲染
- Core 继续复用现有 `secret env -> runtime.env` 链路
- 老 skill 无需迁移即可继续工作

## 3. 方案

采用“双层模型”：

1. 描述层：`credential descriptor`
2. 运行时层：`env`

结论是：

- `descriptor` 负责表达“这个凭证是什么、怎么展示”
- `env` 负责表达“这个值怎么存、怎么下发给 runtime”

## 4. 最小字段模型

`credential descriptor` 的最小字段定义为：

```yaml
credentials:
  - id: openai_api_key
    env: OPENAI_API_KEY
    label: OpenAI API Key
    description: 用于访问 OpenAI
    secret: true
    required: true
    input: password
    help_url: https://platform.openai.com/api-keys
    group: llm_provider
```

字段说明：

- `id`：descriptor 稳定标识
- `env`：运行时实际注入的环境变量名
- `label`：用户可见字段名
- `description`：字段说明
- `secret`：是否按敏感值处理
- `required`：是否为必填项
- `input`：前端输入类型，首期仅支持 `password | text | url`
- `help_url`：获取凭证帮助链接
- `group`：分组标识，供前端表达“同组满足任一项即可”

## 5. 兼容规则

- 若 skill 提供 `credentials`，前端优先按 `credentials` 渲染
- 若 skill 不提供 `credentials`，前端回退到 `requires_env`
- Core 解析 `SKILL.md` 时，会把 `credentials[].env` 自动投影回 `requires_env`
- manifest 中同时保留结构化 `credentials` 与兼容的 `requires.env`

## 6. 存储与运行时策略

本次不引入新的凭证表或新的部署路径：

- 继续使用实例级 secret env 作为存储真源
- 继续通过 Core 加密存储
- 继续在部署时写入 `runtime.env`
- 继续通过 Docker `env_file` 注入 OpenClaw runtime

也就是说，本次不把存储真源从 `env name -> value` 改为 `credential id -> value`。

## 7. UI 策略

- 技能详情抽屉显示 `label / description / help_url`
- 输入保存和清空仍然按 env 键提交给 Core
- V1 继续采用 write-only 策略，不回显旧值
- 对于未提供 descriptor 的 skill，仍显示原始 env 名

## 8. 非目标

- 不在本轮引入组织级共享凭证
- 不在本轮引入 OAuth descriptor
- 不在本轮引入复杂动态表单
- 不在本轮引入新的凭证数据库模型

## 9. 演进方向

如果后续需要更强的产品能力，可以在本方案基础上继续扩展：

- 组织级共享 secret
- 用户级 token
- provider 组满足策略
- 更强的字段校验和连通性测试
- `credential id` 级别的治理和审计

本次设计的关键约束是：  
**运行时底座保持稳定，产品描述能力渐进增强。**
