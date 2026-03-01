#!/usr/bin/env bash
#
# local-verify.sh — 本地端到端验证脚本
#
# 在开发机上跑通完整的 Phase 2 流程：
#   Core API → Bridge WS → Mock Plugin → Chat UI
#
# 前提条件：
#   - PostgreSQL 已运行 (docker compose up -d)
#   - Core 已启动 (uvicorn app.main:app --reload)
#   - UI 已启动 (npm run dev, port 5174)
#
# Usage:
#   ./scripts/local-verify.sh           # 创建测试数据 + 启动 mock bridge
#   ./scripts/local-verify.sh setup     # 仅创建测试数据，打印 bridge_token
#   ./scripts/local-verify.sh mock      # 使用已有 bridge_token 启动 mock
#   ./scripts/local-verify.sh cleanup   # 清理测试数据
#
set -euo pipefail

CORE_URL="http://localhost:8000"
CORE_WS_URL="ws://localhost:8000/api/v1/bridge/ws"
ADMIN_USER="admin"
ADMIN_PASS="admin123"

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
STATE_FILE="$SCRIPT_DIR/.local-verify-state.json"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
CYAN='\033[0;36m'
NC='\033[0m'

info()  { echo -e "${CYAN}[INFO]${NC} $*"; }
ok()    { echo -e "${GREEN}[OK]${NC} $*"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $*"; }
fail()  { echo -e "${RED}[FAIL]${NC} $*"; exit 1; }

# ── Helpers ──────────────────────────────────────────────────────

check_deps() {
    command -v curl >/dev/null || fail "需要 curl"
    command -v python3 >/dev/null || fail "需要 python3"
    python3 -c "import websockets" 2>/dev/null || {
        warn "websockets 未安装，正在安装..."
        pip3 install websockets -q || uv pip install websockets -q
    }
}

check_services() {
    info "检查服务状态..."
    curl -sf "$CORE_URL/health" >/dev/null 2>&1 || fail "Core API 未运行，请先启动: cd soulstore-core && uv run uvicorn app.main:app --reload"
    ok "Core API 正常 ($CORE_URL)"

    curl -sf "http://localhost:5174" >/dev/null 2>&1 && ok "UI 正常 (http://localhost:5174)" || warn "UI 未运行 (可选): cd soul-ui && npm run dev"
}

login() {
    info "登录获取 token..."
    local resp
    resp=$(curl -sf "$CORE_URL/api/v1/auth/login" \
        -H "Content-Type: application/json" \
        -d "{\"username\":\"$ADMIN_USER\",\"password\":\"$ADMIN_PASS\"}" 2>&1) || fail "登录失败，检查 Core 是否已 seed"

    TOKEN=$(echo "$resp" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
    [ -n "$TOKEN" ] || fail "无法获取 token"
    ok "登录成功"
}

api_get() {
    curl -sf "$CORE_URL$1" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json"
}

api_post() {
    curl -sf "$CORE_URL$1" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d "$2"
}

api_delete() {
    curl -sf -X DELETE "$CORE_URL$1" -H "Authorization: Bearer $TOKEN" -o /dev/null -w "%{http_code}"
}

save_state() {
    cat > "$STATE_FILE" << EOFSTATE
{
  "ecs_id": "$ECS_ID",
  "instance_id": "$INSTANCE_ID",
  "bridge_token": "$BRIDGE_TOKEN"
}
EOFSTATE
    info "状态已保存到 $STATE_FILE"
}

load_state() {
    [ -f "$STATE_FILE" ] || fail "未找到状态文件 $STATE_FILE，请先运行 setup"
    ECS_ID=$(python3 -c "import json; d=json.load(open('$STATE_FILE')); print(d['ecs_id'])")
    INSTANCE_ID=$(python3 -c "import json; d=json.load(open('$STATE_FILE')); print(d['instance_id'])")
    BRIDGE_TOKEN=$(python3 -c "import json; d=json.load(open('$STATE_FILE')); print(d['bridge_token'])")
}

# ── Core Logic ───────────────────────────────────────────────────

setup_test_data() {
    login

    # 1. 创建模拟 ECS (指向 localhost，SSH 信息为占位符)
    info "创建本地模拟 ECS..."
    local ecs_resp
    ecs_resp=$(api_post "/api/v1/ecs" '{
        "name": "local-dev-machine",
        "description": "本地开发机模拟 ECS，用于端到端验证",
        "provider": "local",
        "region": "local",
        "ssh": {
            "host": "127.0.0.1",
            "port": 22,
            "username": "dev",
            "auth_type": "password",
            "password": "not-used-for-local-testing"
        },
        "tags": ["local", "dev", "e2e-test"]
    }') || fail "创建 ECS 失败"

    ECS_ID=$(echo "$ecs_resp" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")
    ok "ECS 已创建: $ECS_ID"

    # 2. 查询已有的 Soul
    info "查询 Soul 列表..."
    local souls_resp soul_id
    souls_resp=$(api_get "/api/v1/souls") || warn "查询 Soul 失败"
    soul_id=$(echo "$souls_resp" | python3 -c "
import sys, json
souls = json.load(sys.stdin)
print(souls[0]['id'] if souls else '')
" 2>/dev/null) || soul_id=""

    local soul_json="null"
    if [ -n "$soul_id" ]; then
        soul_json="\"$soul_id\""
        ok "使用已有 Soul: $soul_id"
    else
        warn "没有找到 Soul，OpenClaw 实例将不关联灵魂"
    fi

    # 3. 创建 OpenClaw 实例
    info "创建 OpenClaw 实例..."
    local oc_resp
    oc_resp=$(api_post "/api/v1/shells/openclaw" "{
        \"name\": \"local-test-agent\",
        \"ecs_id\": \"$ECS_ID\",
        \"soul_id\": $soul_json,
        \"model_provider\": \"mock\",
        \"model_name\": \"mock-model/echo-v1\",
        \"api_key\": \"sk-mock-not-real\"
    }") || fail "创建 OpenClaw 实例失败"

    INSTANCE_ID=$(echo "$oc_resp" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")
    BRIDGE_TOKEN=$(echo "$oc_resp" | python3 -c "import sys,json; print(json.load(sys.stdin)['bridge_token'])")

    ok "OpenClaw 实例已创建: $INSTANCE_ID"
    echo ""
    echo -e "  ${CYAN}Instance ID:${NC}  $INSTANCE_ID"
    echo -e "  ${CYAN}Bridge Token:${NC} $BRIDGE_TOKEN"
    echo ""

    save_state
}

run_mock_bridge() {
    echo ""
    echo -e "${GREEN}================================================${NC}"
    echo -e "${GREEN}  启动 Mock Bridge Client${NC}"
    echo -e "${GREEN}================================================${NC}"
    echo ""
    echo -e "  Instance ID:  ${CYAN}$INSTANCE_ID${NC}"
    echo -e "  Bridge Token: ${CYAN}${BRIDGE_TOKEN:0:16}...${NC}"
    echo -e "  Core WS:      ${CYAN}$CORE_WS_URL${NC}"
    echo ""
    echo -e "  ${YELLOW}测试方法:${NC}"
    echo -e "    1. 打开浏览器: ${CYAN}http://localhost:5174${NC}"
    echo -e "    2. 登录: ${CYAN}admin / admin123${NC}"
    echo -e "    3. 进入 OpenClaw → 实例列表 → 点击实例"
    echo -e "    4. 进入聊天界面发送消息"
    echo -e "    5. 或直接用 curl 测试 (见下方)"
    echo ""
    echo -e "  ${YELLOW}curl 测试:${NC}"
    echo -e "    # 登录"
    echo -e "    TOKEN=\$(curl -s $CORE_URL/api/v1/auth/login -H 'Content-Type: application/json' \\"
    echo -e "      -d '{\"username\":\"admin\",\"password\":\"admin123\"}' | python3 -c 'import sys,json;print(json.load(sys.stdin)[\"access_token\"])')"
    echo ""
    echo -e "    # 发送消息"
    echo -e "    curl -s $CORE_URL/api/v1/chat/send \\"
    echo -e "      -H 'Authorization: Bearer \$TOKEN' -H 'Content-Type: application/json' \\"
    echo -e "      -d '{\"instance_id\":\"$INSTANCE_ID\",\"message\":\"你好\"}' | python3 -m json.tool"
    echo ""
    echo -e "    # 查看消息历史"
    echo -e "    curl -s '$CORE_URL/api/v1/chat/messages?instance_id=$INSTANCE_ID&session_key=<session_key>' \\"
    echo -e "      -H 'Authorization: Bearer \$TOKEN' | python3 -m json.tool"
    echo ""
    echo -e "  ${YELLOW}Ctrl+C 退出 mock bridge${NC}"
    echo ""

    cd "$SCRIPT_DIR/.."
    python3 scripts/mock-bridge-client.py "$BRIDGE_TOKEN" --core-ws "$CORE_WS_URL"
}

cleanup_test_data() {
    login
    load_state

    info "清理测试数据..."

    local code
    code=$(api_delete "/api/v1/shells/$INSTANCE_ID")
    [ "$code" = "204" ] && ok "已删除 OpenClaw 实例: $INSTANCE_ID" || warn "删除实例失败 (HTTP $code)"

    code=$(api_delete "/api/v1/ecs/$ECS_ID")
    [ "$code" = "204" ] && ok "已删除 ECS: $ECS_ID" || warn "删除 ECS 失败 (HTTP $code)"

    rm -f "$STATE_FILE"
    ok "清理完成"
}

# ── Main ─────────────────────────────────────────────────────────

main() {
    local cmd="${1:-all}"

    check_deps

    case "$cmd" in
        setup)
            check_services
            setup_test_data
            echo ""
            ok "测试数据已创建。运行以下命令启动 mock bridge:"
            echo ""
            echo "  python3 scripts/mock-bridge-client.py $BRIDGE_TOKEN"
            echo ""
            ;;
        mock)
            check_services
            load_state
            run_mock_bridge
            ;;
        cleanup)
            cleanup_test_data
            ;;
        all)
            check_services
            setup_test_data
            run_mock_bridge
            ;;
        *)
            echo "Usage: $0 [setup|mock|cleanup|all]"
            exit 1
            ;;
    esac
}

main "$@"
