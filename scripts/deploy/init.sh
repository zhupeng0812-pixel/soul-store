#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

ensure_deploy_dirs
copy_example_if_missing "$POSTGRES_ENV_EXAMPLE" "$POSTGRES_ENV_FILE"
copy_example_if_missing "$CORE_ENV_EXAMPLE" "$CORE_ENV_FILE"
copy_example_if_missing "$UI_ENV_EXAMPLE" "$UI_ENV_FILE"

log "已初始化部署目录: $DEPLOY_ROOT"
echo "环境文件:"
echo "  - $POSTGRES_ENV_FILE"
echo "  - $CORE_ENV_FILE"
echo "  - $UI_ENV_FILE"
echo ""
echo "下一步："
echo "  1. 编辑上述 env 文件"
echo "  2. 执行 scripts/deploy/build-release.sh"
echo "  3. 执行 scripts/deploy/activate-release.sh"
echo "  4. 执行 scripts/deploy/start.sh"
