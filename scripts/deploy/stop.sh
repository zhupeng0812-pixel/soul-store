#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

ensure_deploy_dirs

stop_pid_file "soul-ui" "$RUN_DIR/soul-ui.pid"
stop_pid_file "soulstore-core" "$RUN_DIR/soulstore-core.pid"

if [[ "${1:-}" == "--with-db" ]]; then
  load_env_file "$POSTGRES_ENV_FILE"
  log "停止 PostgreSQL"
  postgres_compose stop postgres
fi

log "停止完成"
