#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck source=lib.sh
source "$SCRIPT_DIR/lib.sh"

VERSION="${1:-$(date +%Y%m%d-%H%M%S)}"
RELEASE_DIR="$RELEASES_DIR/$VERSION"

require_cmd git
require_cmd rsync
require_cmd uv
require_cmd npm

ensure_deploy_dirs
load_env_file "$UI_ENV_FILE"

[[ ! -e "$RELEASE_DIR" ]] || die "release 已存在: $RELEASE_DIR"

# Use ${VAR-default} (no colon) so explicitly empty VITE_API_BASE_URL= is honored
UI_API_BASE_URL="${VITE_API_BASE_URL-http://127.0.0.1:8000}"
GIT_SHA="$(git -C "$REPO_ROOT" rev-parse HEAD)"

log "构建 soul-ui dist (VITE_API_BASE_URL=$UI_API_BASE_URL)"
(
  cd "$REPO_ROOT/soul-ui"
  if ! npm ci; then
    warn "npm ci 失败，回退到 npm install。请后续修正 soul-ui/package-lock.json 与 package.json 的漂移。"
    npm install
  fi
  VITE_API_BASE_URL="$UI_API_BASE_URL" npm run build
)

log "构建 soul-bridge-plugin dist"
(
  cd "$REPO_ROOT/soul-bridge-plugin"
  if ! npm ci; then
    warn "soul-bridge-plugin npm ci 失败，回退到 npm install。"
    npm install
  fi
  npm run build
)

log "组装 release 目录: $RELEASE_DIR"
mkdir -p "$RELEASE_DIR"

rsync -a \
  --exclude '.venv/' \
  --exclude '__pycache__/' \
  --exclude '.pytest_cache/' \
  --exclude 'tests/' \
  "$REPO_ROOT/soulstore-core/" "$RELEASE_DIR/soulstore-core/"

rsync -a \
  --exclude '.venv/' \
  --exclude '__pycache__/' \
  --exclude '.pytest_cache/' \
  --exclude 'tests/' \
  "$REPO_ROOT/soul-agent/" "$RELEASE_DIR/soul-agent/"

mkdir -p "$RELEASE_DIR/soul-bridge-plugin"
rsync -a "$REPO_ROOT/soul-bridge-plugin/dist/" "$RELEASE_DIR/soul-bridge-plugin/dist/"

mkdir -p "$RELEASE_DIR/soul-ui"
rsync -a "$REPO_ROOT/soul-ui/dist/" "$RELEASE_DIR/soul-ui/dist/"

mkdir -p "$RELEASE_DIR/support"
cp "$SCRIPT_DIR/serve_spa.py" "$RELEASE_DIR/support/serve_spa.py"

# Nginx 配置模板（可选，部署时手动 include 或 ln -s 到 /etc/nginx/conf.d/）
if [[ -d "$REPO_ROOT/deploy/nginx" ]]; then
  rsync -a "$REPO_ROOT/deploy/nginx/" "$RELEASE_DIR/support/nginx/"
fi

cat > "$RELEASE_DIR/release.txt" <<EOF
version=$VERSION
git_sha=$GIT_SHA
built_at=$(date '+%Y-%m-%d %H:%M:%S %z')
vite_api_base_url=$UI_API_BASE_URL
EOF

log "release 构建完成"
echo "$RELEASE_DIR"
