#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
SERVICE_DIR="$REPO_ROOT/services/dingtalk-gateway"

if ! command -v uv >/dev/null 2>&1; then
  echo "uv 未安装，无法运行 DingTalk gateway 部署脚本" >&2
  exit 1
fi

if [[ $# -eq 0 ]]; then
  set -- deploy
fi

cd "$SERVICE_DIR"
uv run python tools/vertex_deploy.py "$@"
