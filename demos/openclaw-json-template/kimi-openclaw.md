{
  "meta": {
    "lastTouchedVersion": "2026.2.13",
    "lastTouchedAt": "2026-02-22T06:53:43.414Z"
  },
  "env": {
    "KIMI_API_KEY": "sk-kimi-TdizrUxddx7Ed3U6b3im9OmqlcYIC11QkobJVYVkU6fGap0Pu4btuG8DQdXBb7Mh",
    "KIMI_PLUGIN_API_KEY": "sk-kimi-TdizrUxddx7Ed3U6b3im9OmqlcYIC11QkobJVYVkU6fGap0Pu4btuG8DQdXBb7Mh"
  },
  "wizard": {
    "lastRunAt": "2026-02-14T17:31:32.848Z",
    "lastRunVersion": "2026.2.13",
    "lastRunCommand": "configure",
    "lastRunMode": "local"
  },
  "auth": {
    "profiles": {
      "kimi-coding:default": {
        "provider": "kimi-coding",
        "mode": "api_key"
      }
    }
  },
  "models": {
    "mode": "merge",
    "providers": {
      "kimi-coding": {
        "baseUrl": "https://api.kimi.com/coding",
        "apiKey": "sk-kimi-TdizrUxddx7Ed3U6b3im9OmqlcYIC11QkobJVYVkU6fGap0Pu4btuG8DQdXBb7Mh",
        "api": "anthropic-messages",
        "headers": {
          "User-Agent": "Kimi Claw Plugin"
        },
        "models": [
          {
            "id": "k2p5",
            "name": "k2p5",
            "contextWindow": 262144,
            "maxTokens": 32768,
            "headers": {
              "User-Agent": "Kimi Claw Plugin"
            }
          }
        ]
      }
    }
  },
  "agents": {
    "defaults": {
      "model": {
        "primary": "kimi-coding/k2p5"
      },
      "models": {
        "kimi-coding/k2p5": {
          "alias": "Kimi K2.5"
        }
      },
      "workspace": "/root/.openclaw/workspace",
      "compaction": {
        "mode": "safeguard"
      },
      "maxConcurrent": 4,
      "subagents": {
        "maxConcurrent": 8
      }
    }
  },
  "messages": {
    "ackReactionScope": "group-mentions"
  },
  "commands": {
    "native": "auto",
    "nativeSkills": "auto"
  },
  "channels": {
    "dingtalk-connector": {
      "enabled": true,
      "clientId": "dingitsspxblipincwen",
      "clientSecret": "Vt-CmU2K4Ao4HIWslOT8k8YXVzKjCLZ4IWQ_1Jl5zUuCe3f5vqRdeFil-ht0NlLx",
      "gatewayToken": "1ba823b2ec1d449982c37905bb99b6291621e9ecf922095a",
      "sessionTimeout": 1800000
    }
  },
  "gateway": {
    "port": 18789,
    "mode": "local",
    "bind": "loopback",
    "auth": {
      "mode": "token",
      "token": "1ba823b2ec1d449982c37905bb99b6291621e9ecf922095a"
    },
    "tailscale": {
      "mode": "off",
      "resetOnExit": false
    },
    "http": {
      "endpoints": {
        "chatCompletions": {
          "enabled": true
        }
      }
    },
    "nodes": {
      "denyCommands": [
        "camera.snap",
        "camera.clip",
        "screen.record",
        "calendar.add",
        "contacts.add",
        "reminders.add"
      ]
    }
  },
  "plugins": {
    "load": {
      "paths": [
        "/root/.openclaw/extensions/kimi-claw"
      ]
    },
    "entries": {
      "feishu": {
        "enabled": true
      },
      "dingtalk-connector": {
        "enabled": true
      },
      "kimi-claw": {
        "enabled": true,
        "config": {
          "bridge": {
            "mode": "acp",
            "url": "wss://www.kimi.com/api-claw/bots/agent-ws",
            "kimiapiHost": "https://www.kimi.com/api-claw",
            "instanceId": "connector-c-kimiclaw-test",
            "deviceId": "c-kimiclaw-test",
            "historyPendingTimeoutMs": 15000,
            "bot_type": "remote",
            "token": "sk-H7OISSNXHHWHB6M24FNZTHZUQ7",
            "kimiFileDownloadDir": "./openclaw/kimi/downloads",
            "forwardThinking": false,
            "forwardToolCalls": false,
            "promptTimeoutMs": 1800000,
            "kimiCodeAPIKey": "sk-kimi-TdizrUxddx7Ed3U6b3im9OmqlcYIC11QkobJVYVkU6fGap0Pu4btuG8DQdXBb7Mh",
            "kimiPluginAPIKey": "sk-kimi-TdizrUxddx7Ed3U6b3im9OmqlcYIC11QkobJVYVkU6fGap0Pu4btuG8DQdXBb7Mh",
            "kimiCodeBaseURL": "https://api.kimi.com/coding",
            "shell": {
              "enabled": true
            }
          },
          "gateway": {
            "url": "ws://127.0.0.1:18789",
            "agentId": "main",
            "token": "1ba823b2ec1d449982c37905bb99b6291621e9ecf922095a"
          },
          "retry": {
            "baseMs": 1000,
            "maxMs": 600000,
            "maxAttempts": 0
          },
          "log": {
            "enabled": true,
            "verbose": false
          },
          "defaultModel": {
            "enabled": true,
            "provider": "kimi-coding",
            "modelId": "k2p5",
            "apiKey": "sk-kimi-TdizrUxddx7Ed3U6b3im9OmqlcYIC11QkobJVYVkU6fGap0Pu4btuG8DQdXBb7Mh",
            "baseUrl": "https://api.kimi.com/coding"
          }
        }
      },
      "kimi-search": {
        "enabled": true,
        "config": {
          "search": {
            "baseUrl": "https://api.kimi.com/coding/v1/search"
          },
          "fetch": {
            "baseUrl": "https://api.kimi.com/coding/v1/fetch"
          }
        }
      }
    },
    "installs": {
      "feishu": {
        "source": "npm",
        "spec": "@m1heng-clawd/feishu",
        "installPath": "/root/.openclaw/extensions/feishu",
        "version": "0.1.9",
        "installedAt": "2026-02-14T16:39:17.689Z"
      },
      "dingtalk-connector": {
        "source": "npm",
        "spec": "@dingtalk-real-ai/dingtalk-connector@0.7.9",
        "installPath": "/root/.openclaw/extensions/dingtalk-connector",
        "version": "0.6.0",
        "installedAt": "2026-02-14T16:41:33.851Z"
      }
    }
  }
}
