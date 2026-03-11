#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

ensure_deploy_dirs

TARGET="${1:-}"
if [[ -z "$TARGET" ]]; then
  TARGET="$(ls -1 "$RELEASES_DIR" | sort | tail -n 1 || true)"
fi

[[ -n "$TARGET" ]] || die "没有可激活的 release"
[[ -d "$RELEASES_DIR/$TARGET" ]] || die "release 不存在: $RELEASES_DIR/$TARGET"

ln -sfn "$RELEASES_DIR/$TARGET" "$CURRENT_LINK"
log "已激活 release: $TARGET"
echo "current -> $(readlink "$CURRENT_LINK")"
