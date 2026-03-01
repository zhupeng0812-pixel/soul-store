{
  "meta": {
    "lastTouchedVersion": "2026.2.13",
    "lastTouchedAt": "2026-02-16T06:21:27.883Z"
  },
  "auth": {
    "profiles": {
      "minimax:default": {
        "provider": "minimax",
        "mode": "api_key"
      }
    }
  },
  "models": {
    "mode": "merge",
    "providers": {
      "minimax": {
        "baseUrl": "http://127.0.0.1:8766",
        "api": "anthropic-messages",
        "apiKey": "（已隐藏）",
        "models": [
          { "id": "auto", "name": "Auto Model" }
        ]
      }
    }
  },
  "agents": {
    "defaults": {
      "model": { "primary": "minimax/auto" },
      "workspace": "/workspace",
      "compaction": { "mode": "safeguard" },
      "maxConcurrent": 4,
      "subagents": { "maxConcurrent": 8 }
    },
    "list": [
      {
        "id": "main",
        "default": true,
        "subagents": { "allowAgents": ["*"] }
      }
    ]
  },
  "plugins": {
    "load": {
      "paths": [
        "/app/openclaw/extensions/claw-bridge",
        "/app/openclaw/extensions/feishu",
        "/app/openclaw/extensions/dingtalk",
        "/app/openclaw/extensions/matrix-mcp"
      ]
    },
    "entries": {
      "claw-bridge": { "config": { "verbose": false } }
    }
  },
  "gateway": {
    "port": 18789,
    "mode": "local",
    "bind": "loopback",
    "auth": { "mode": "token", "token": "（已隐藏）" },
    "tailscale": { "mode": "off", "resetOnExit": false },
    "nodes": {
      "denyCommands": [
        "camera.snap", "camera.clip", "screen.record",
        "calendar.add", "contacts.add", "reminders.add"
      ]
    },
    "reload": { "mode": "hot", "debounceMs": 300 }
  },
  "logging": {
    "file": "/workspace-inner/claw_logs/openclaw-2026-03-01.log"
  },
  "tools": {
    "deny": ["image", "web_search", "web_fetch"],
    "media": { "image": { "enabled": false } },
    "web": {
      "search": { "enabled": false },
      "fetch": { "enabled": false }
    }
  },
  "messages": { "ackReactionScope": "group-mentions" },
  "commands": { "native": "auto", "nativeSkills": "auto" }
}