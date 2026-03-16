#!/usr/bin/env bash
#
# setup.sh — 初始化本地 OpenClaw 实例
#
# 1. 从 .env 读取配置
# 2. 查询 Core API 获取实例信息
# 3. 渲染 openclaw.json 模板
# 4. 启动容器
#
# Usage:
#   ./openclaw-local/setup.sh          # 初始化 + 启动
#   ./openclaw-local/setup.sh start    # 仅启动
#   ./openclaw-local/setup.sh stop     # 停止
#   ./openclaw-local/setup.sh logs     # 查看日志
#   ./openclaw-local/setup.sh restart  # 重启
#
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SCRIPT_DIR"

CORE_URL="http://localhost:8000"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

info()  { echo -e "${CYAN}[INFO]${NC} $*"; }
ok()    { echo -e "${GREEN}[OK]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
fail()  { echo -e "${RED}[FAIL]${NC} $*"; exit 1; }

load_env() {
    [ -f .env ] || fail ".env 不存在，请从 .env 复制并填写 GOOGLE_API_KEY"
    while IFS='=' read -r key value; do
        [[ -z "$key" || "$key" =~ ^[[:space:]]*# ]] && continue
        key=$(echo "$key" | xargs)
        value=$(echo "$value" | xargs)
        export "$key=$value"
    done < .env
}

check_api_key() {
    if [[ -z "${GOOGLE_API_KEY:-}" || "${GOOGLE_API_KEY}" == *"在此填入"* ]]; then
        echo ""
        fail "请先在 openclaw-local/.env 中填写 GOOGLE_API_KEY\n\n  获取地址: ${CYAN}https://aistudio.google.com/apikey${NC}\n"
    fi
}

render_config() {
    info "生成 openclaw.json..."

    local BRIDGE_TOKEN="localdev-bridge-00000000000000000000000000000000"
    local INSTANCE_ID

    # 从 Core API 获取实例 ID
    local login_resp
    login_resp=$(curl -sf "$CORE_URL/api/v1/auth/login" \
        -H "Content-Type: application/json" \
        -d '{"username":"admin","password":"admin123"}' 2>/dev/null) || fail "Core API 未运行"
    local token
    token=$(echo "$login_resp" | python3 -c "import sys,json;print(json.load(sys.stdin)['access_token'])")

    INSTANCE_ID=$(curl -sf "$CORE_URL/api/v1/shells/openclaw/list" \
        -H "Authorization: Bearer $token" | python3 -c "
import sys, json

payload = json.load(sys.stdin)
if isinstance(payload, dict):
    instances = payload.get('items', [])
elif isinstance(payload, list):
    instances = payload
else:
    instances = []

for item in instances:
    if isinstance(item, dict) and item.get('name') == 'local-dev-agent':
        print(item.get('id', ''))
        break
else:
    print('')
") || INSTANCE_ID=""

    [ -n "$INSTANCE_ID" ] || fail "找不到 local-dev-agent 实例，请先运行 seed"

    info "Instance ID: $INSTANCE_ID"

    python3 - <<PYEOF
import json, os, pathlib

template = pathlib.Path('openclaw.json.template').read_text()

replacements = {
    '\${GOOGLE_API_KEY}': os.environ.get('GOOGLE_API_KEY', ''),
    '\${OPENCLAW_GATEWAY_TOKEN}': os.environ.get('OPENCLAW_GATEWAY_TOKEN', ''),
    '\${BRIDGE_TOKEN}': '$BRIDGE_TOKEN',
    '\${INSTANCE_ID}': '$INSTANCE_ID',
}

for k, v in replacements.items():
    template = template.replace(k, v)

cfg = json.loads(template)

providers = cfg.get('models', {}).get('providers', {})
for name, p in list(providers.items()):
    if not p.get('apiKey'):
        del providers[name]

out = pathlib.Path('data/config/openclaw.json')
out.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))
print(f'写入: {out}')
PYEOF

    ok "openclaw.json 已生成"
}

cmd_setup() {
    echo ""
    echo -e "${BOLD}═══════════════════════════════════${NC}"
    echo -e "${BOLD}  SoulStore OpenClaw 本地部署${NC}"
    echo -e "${BOLD}═══════════════════════════════════${NC}"
    echo ""

    load_env
    check_api_key

    # 检查 Core 是否运行
    curl -sf "$CORE_URL/health" >/dev/null 2>&1 || fail "Core API 未运行 (http://localhost:8000)"
    ok "Core API 正常"

    # 检查 soul-bridge-plugin 是否已编译
    [ -f "../soul-bridge-plugin/dist/index.js" ] || fail "soul-bridge-plugin 未编译，请先: cd soul-bridge-plugin && npm run build"
    ok "soul-bridge-plugin 已就绪"

    render_config

    info "启动 OpenClaw 容器..."
    docker compose up -d

    echo ""
    info "等待容器启动..."
    sleep 5

    local health
    health=$(docker inspect --format='{{.State.Health.Status}}' soulstore-openclaw-local 2>/dev/null || echo "unknown")

    if docker ps --filter "name=soulstore-openclaw-local" --filter "status=running" -q | grep -q .; then
        ok "容器已启动"
    else
        warn "容器可能启动失败，检查日志:"
        docker compose logs --tail=30
        exit 1
    fi

    echo ""
    echo -e "${BOLD}═══════════════════════════════════${NC}"
    echo -e "${GREEN}  部署完成${NC}"
    echo -e "${BOLD}═══════════════════════════════════${NC}"
    echo ""
    echo -e "  OpenClaw Gateway: ${CYAN}ws://localhost:18789${NC}"
    echo -e "  Bridge 连接目标:  ${CYAN}ws://host.docker.internal:8000/api/v1/bridge/ws${NC}"
    echo -e "  模型:             ${CYAN}google/gemini-2.5-flash-preview-04-17${NC}"
    echo ""
    echo -e "  查看日志: ${CYAN}cd openclaw-local && docker compose logs -f${NC}"
    echo -e "  UI 聊天:  ${CYAN}http://localhost:5174${NC}"
    echo ""
}

cmd_start() {
    load_env
    docker compose up -d
    ok "容器已启动"
}

cmd_stop() {
    docker compose down
    ok "容器已停止"
}

cmd_logs() {
    docker compose logs -f --tail=100
}

cmd_restart() {
    load_env
    docker compose restart
    ok "容器已重启"
}

cmd_status() {
    docker compose ps
    echo ""
    # Check bridge connection
    local resp
    resp=$(curl -sf "$CORE_URL/health" 2>/dev/null) || resp='{"bridge_connections": "?"}'
    echo "$resp" | python3 -c "
import sys,json
d=json.load(sys.stdin)
conns=d.get('bridge_connections',0)
print(f'  Core Bridge 连接数: {conns}')
"
}

CMD="${1:-setup}"
case "$CMD" in
    setup)   cmd_setup ;;
    start)   cmd_start ;;
    stop)    cmd_stop ;;
    logs)    cmd_logs ;;
    restart) cmd_restart ;;
    status)  cmd_status ;;
    *)
        echo "Usage: $0 [setup|start|stop|logs|restart|status]"
        exit 1
        ;;
esac
