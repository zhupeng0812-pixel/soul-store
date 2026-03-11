#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

SERVICE="${1:-core}"
LINES="${TAIL_LINES:-200}"

case "$SERVICE" in
  core)
    exec tail -n "$LINES" -f "$LOG_DIR/soulstore-core.log"
    ;;
  ui)
    exec tail -n "$LINES" -f "$LOG_DIR/soul-ui.log"
    ;;
  postgres)
    load_env_file "$POSTGRES_ENV_FILE"
    exec postgres_compose logs -f postgres
    ;;
  *)
    die "未知服务: $SERVICE，可选 core | ui | postgres"
    ;;
esac
