# Kimi 用于 OpenClaw `web_search` 的配置说明

## 目标
让 OpenClaw 的 `web_search` 使用 **Kimi / Moonshot 中国区**。

---

## 配置要点
要让中国区 Kimi 搜索跑通，需要同时满足以下几项：

### Core 平台环境变量
如果你是通过 SoulStore Core 统一下发实例配置，平台侧建议使用：

```bash
SOULSTORE_OPENCLAW_WEB_SEARCH_PROVIDER=kimi
SOULSTORE_OPENCLAW_WEB_SEARCH_MOONSHOT_API_KEY=your-api-key
SOULSTORE_OPENCLAW_WEB_SEARCH_MOONSHOT_BASE_URL=https://api.moonshot.cn/v1
SOULSTORE_OPENCLAW_WEB_SEARCH_MOONSHOT_MODEL=moonshot-v1-128k
```

旧的 `SOULSTORE_OPENCLAW_WEB_SEARCH_KIMI_*` 变量仍然兼容，但现在推荐统一改成 `MOONSHOT` 口径。

### 1. 放行 `moonshot` 插件
在 `openclaw.json` 中确保 `plugins.allow` 包含 `moonshot`：

```json
{
  "plugins": {
    "allow": [
      "moonshot"
    ]
  }
}
```

如果你的环境里还有其他必须插件，可以保留原有项，只要确保 `moonshot` 在列表中即可。

---

### 2. 显式把 `web_search` provider 设为 `kimi`
在 `openclaw.json` 中添加：

```json
{
  "tools": {
    "web": {
      "search": {
        "enabled": true,
        "provider": "kimi"
      }
    }
  }
}
```

> 注意：这里要写的是 `kimi`，不是 `moonshot`。

---

### 3. 提供 Kimi / Moonshot API Key
可通过环境变量提供，例如：

```json
{
  "env": {
    "MOONSHOT_API_KEY": "your-api-key"
  }
}
```

也可以使用 `KIMI_API_KEY`，但当前配置中使用的是 `MOONSHOT_API_KEY`。

---

### 4. 注意当前上游 OpenClaw 的 schema 限制
当前实测可用配置应与本机已跑通的 `~/.openclaw/openclaw.json` 保持一致，`plugins.entries.moonshot.config.webSearch` 需要：

```json
{
  "plugins": {
    "entries": {
      "moonshot": {
        "config": {
          "webSearch": {
            "apiKey": "your-api-key",
            "baseUrl": "https://api.moonshot.cn/v1",
            "model": "moonshot-v1-128k"
          }
        }
      }
    }
  }
}
```

实测如果加入 `apiKeyEnv` 这类额外字段，Gateway 会直接报：

```text
plugins.entries.moonshot.config.webSearch: invalid config: must NOT have additional properties
```

所以在当前 SoulStore 对接上游 OpenClaw 时，部署配置必须遵守这个限制：
- 保留 `apiKey`
- 保留 `baseUrl`
- 保留 `model`
- 不要加入 `apiKeyEnv`

---

## 推荐的完整示例

```json
{
  "tools": {
    "web": {
      "search": {
        "enabled": true,
        "provider": "kimi"
      }
    }
  },
  "plugins": {
    "allow": [
      "moonshot"
    ],
    "entries": {
      "moonshot": {
        "config": {
          "webSearch": {
            "apiKey": "your-api-key",
            "baseUrl": "https://api.moonshot.cn/v1",
            "model": "moonshot-v1-128k"
          }
        }
      }
    }
  }
}
```

---

## 已验证结果
按上述方式配置后，`web_search` 已成功通过 Kimi 跑通。

实测返回显示：
- provider: `kimi`
- model: `moonshot-v1-128k`

### 已验证稳定可用的模型
- `moonshot-v1-128k`

### 当前不建议用于这条 `web_search` 工作流的模型
- `kimi-k2.5`
  - 实测报错：thinking / reasoning_content 协议不兼容
- `kimi-k2-0905-preview`
  - 实测现象：请求被中止，未能稳定完成搜索流程

因此，当前建议优先使用：
- `moonshot-v1-128k`

---

## 关键结论
中国区 Kimi 的 `web_search` 不是不能用，关键在于：

1. `provider` 必须写成 `kimi`
2. `moonshot` 插件必须已放行
3. 需要提供有效的 `MOONSHOT_API_KEY`
4. 当前 SoulStore 对接配置下，`moonshot.webSearch` 里不要添加 `apiKeyEnv` 这类额外字段

如果未来上游 OpenClaw 放开 `baseUrl` 等字段，再按新版 schema 调整。
