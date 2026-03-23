#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

ensure_deploy_dirs
load_env_file "$POSTGRES_ENV_FILE"
load_env_file "$CORE_ENV_FILE"
load_env_file "$UI_ENV_FILE"

echo "Deploy root: $DEPLOY_ROOT"
if [[ -L "$CURRENT_LINK" ]]; then
  echo "Current release: $(readlink "$CURRENT_LINK")"
else
  echo "Current release: <none>"
fi

if pid_is_running "$RUN_DIR/soulstore-core.pid"; then
  echo "soulstore-core: running (pid=$(cat "$RUN_DIR/soulstore-core.pid"))"
else
  echo "soulstore-core: stopped"
fi

if pid_is_running "$RUN_DIR/soul-ui.pid"; then
  echo "soul-ui: running (pid=$(cat "$RUN_DIR/soul-ui.pid"))"
else
  echo "soul-ui: stopped"
fi

if [[ -f "$POSTGRES_ENV_FILE" ]]; then
  echo "postgres:"
  postgres_compose ps postgres || true
  idle_timeout="$(query_postgres_setting "idle_in_transaction_session_timeout")"
  if [[ -n "$idle_timeout" ]]; then
    echo "  idle_in_transaction_session_timeout: $idle_timeout"
  elif [[ "${SOUL_DEPLOY_START_POSTGRES:-auto}" =~ ^(0|false|no)$ ]]; then
    echo "  idle_in_transaction_session_timeout: <external postgres, unavailable via current env>"
  fi
fi

echo "logs:"
echo "  core: $LOG_DIR/soulstore-core.log"
echo "  ui:   $LOG_DIR/soul-ui.log"
