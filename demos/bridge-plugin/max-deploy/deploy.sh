#!/usr/bin/env bash
# =============================================================
# deploy.sh — OpenClaw + claw-bridge-plugin + bridge-server
# 自动化部署脚本
#
# 用法：
#   ./deploy.sh [up|down|restart|logs|status|setup|clean]
#
# 首次部署：
#   ./deploy.sh setup   # 初始化配置 + 生成 token
#   ./deploy.sh up      # 启动所有服务
# =============================================================
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# ── 颜色输出 ──────────────────────────────────────────────────
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

info()    { echo -e "${BLUE}[INFO]${NC} $*"; }
success() { echo -e "${GREEN}[OK]${NC}   $*"; }
warn()    { echo -e "${YELLOW}[WARN]${NC} $*"; }
error()   { echo -e "${RED}[ERR]${NC}  $*"; }
step()    { echo -e "\n${BOLD}${CYAN}==>${NC}${BOLD} $*${NC}"; }

# ── 前置检查 ──────────────────────────────────────────────────
check_deps() {
  local missing=()
  for cmd in docker python3; do
    command -v "$cmd" >/dev/null 2>&1 || missing+=("$cmd")
  done
  if ! docker compose version >/dev/null 2>&1; then
    missing+=("docker compose")
  fi
  if [[ ${#missing[@]} -gt 0 ]]; then
    error "缺少依赖: ${missing[*]}"
    exit 1
  fi
}

# ── 加载 .env ─────────────────────────────────────────────────
load_env() {
  if [[ -f .env ]]; then
    # 仅导出非注释行
    set -o allexport
    # shellcheck disable=SC1091
    source <(grep -v '^\s*#' .env | grep -v '^\s*$')
    set +o allexport
  fi
}

# ── 生成随机 Token ────────────────────────────────────────────
gen_token() {
  if command -v openssl >/dev/null 2>&1; then
    openssl rand -hex 32
  else
    python3 -c "import secrets; print(secrets.token_hex(32))"
  fi
}

# ── 写入或更新 .env 中的 key=value ───────────────────────────
upsert_env() {
  local file="$1"
  local key="$2"
  local value="$3"
  if grep -q "^${key}=" "$file" 2>/dev/null; then
    sed -i.bak "s|^${key}=.*|${key}=${value}|" "$file" && rm -f "${file}.bak"
  else
    echo "${key}=${value}" >> "$file"
  fi
}

# ════════════════════════════════════════════════════════════════
# setup — 首次初始化
# ════════════════════════════════════════════════════════════════
cmd_setup() {
  step "初始化部署环境"

  check_deps

  # 1. 创建 .env（如果不存在）
  if [[ ! -f .env ]]; then
    cp .env.example .env
    info "已创建 .env（从 .env.example 复制）"
  else
    warn ".env 已存在，跳过复制"
  fi

  # 2. 自动生成 Gateway Token（如果未填写）
  load_env
  if [[ -z "${OPENCLAW_GATEWAY_TOKEN:-}" ]]; then
    TOKEN="$(gen_token)"
    upsert_env .env OPENCLAW_GATEWAY_TOKEN "$TOKEN"
    success "已自动生成 Gateway Token: ${BOLD}${TOKEN}${NC}"
  else
    info "Gateway Token 已存在，跳过生成"
  fi

  # 3. 创建数据目录
  load_env
  CONFIG_DIR="${OPENCLAW_CONFIG_DIR:-./data/openclaw-config}"
  WORKSPACE_DIR="${OPENCLAW_WORKSPACE_DIR:-./data/workspace}"
  mkdir -p "$CONFIG_DIR" "$WORKSPACE_DIR"
  success "数据目录已就绪: $CONFIG_DIR, $WORKSPACE_DIR"

  # 4. 生成 openclaw.json（如果不存在）
  OPENCLAW_JSON="${CONFIG_DIR}/openclaw.json"
  if [[ ! -f "$OPENCLAW_JSON" ]]; then
    load_env
    TOKEN="${OPENCLAW_GATEWAY_TOKEN:-}"

    # 用 python3 做模板替换（避免 sed 跨平台问题）
    python3 - <<PYEOF
import json, os, re, pathlib

template = pathlib.Path('openclaw.json.template').read_text()

# 替换模板变量
replacements = {
    '\${OPENCLAW_GATEWAY_TOKEN}': os.environ.get('OPENCLAW_GATEWAY_TOKEN', ''),
    '\${ANTHROPIC_API_KEY}':      os.environ.get('ANTHROPIC_API_KEY', ''),
}
for k, v in replacements.items():
    template = template.replace(k, v)

# 解析并美化输出
cfg = json.loads(template)

# 如果没有配置 Anthropic key，移除 providers 里的空 key
providers = cfg.get('models', {}).get('providers', {})
for name, p in list(providers.items()):
    if not p.get('apiKey'):
        del providers[name]

out = pathlib.Path('${OPENCLAW_JSON}')
out.write_text(json.dumps(cfg, indent=2, ensure_ascii=False))
print(f'openclaw.json 已生成: {out}')
PYEOF
    success "openclaw.json 已生成: $OPENCLAW_JSON"
  else
    warn "openclaw.json 已存在，跳过生成"
  fi

  # 5. 检查 claw-bridge-plugin 目录
  PLUGIN_DIR="${CLAW_BRIDGE_PLUGIN_DIR:-./claw-bridge-plugin}"
  if [[ ! -d "$PLUGIN_DIR" ]]; then
    error "claw-bridge-plugin 目录不存在: $PLUGIN_DIR"
    error "请将插件目录放到该路径，或在 .env 中修改 CLAW_BRIDGE_PLUGIN_DIR"
    exit 1
  else
    success "claw-bridge-plugin 就绪: $PLUGIN_DIR"
  fi

  # 6. 检查 bridge-server 目录
  if [[ ! -f bridge-server/Dockerfile ]]; then
    error "bridge-server/Dockerfile 不存在，请确认 bridge-server 目录完整"
    exit 1
  else
    success "bridge-server 就绪"
  fi

  echo ""
  echo -e "${BOLD}Setup 完成！${NC}"
  echo ""
  echo "  下一步："
  echo -e "  1. 编辑 ${CYAN}.env${NC} 填写 API Key 和频道 Token"
  echo -e "  2. 运行 ${CYAN}./deploy.sh up${NC} 启动所有服务"
  echo ""
  load_env
  echo -e "  Gateway Token: ${BOLD}${OPENCLAW_GATEWAY_TOKEN:-（见 .env）}${NC}"
  echo ""
}

# ════════════════════════════════════════════════════════════════
# up — 启动所有服务
# ════════════════════════════════════════════════════════════════
cmd_up() {
  step "启动 OpenClaw 服务栈"
  check_deps
  load_env

  if [[ -z "${OPENCLAW_GATEWAY_TOKEN:-}" ]]; then
    error "OPENCLAW_GATEWAY_TOKEN 未设置，请先运行 ./deploy.sh setup"
    exit 1
  fi

  # bridge-server 先构建
  info "构建 bridge-server 镜像..."
  docker compose build bridge-server

  info "启动服务..."
  docker compose up -d

  # 等待健康检查
  step "等待服务就绪"
  local retries=20
  local i=0
  while [[ $i -lt $retries ]]; do
    BRIDGE_HEALTH="$(docker compose ps --format json bridge-server 2>/dev/null | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('Health',''))" 2>/dev/null || echo '')"
    if [[ "$BRIDGE_HEALTH" == "healthy" ]]; then
      success "bridge-server 健康"
      break
    fi
    info "等待 bridge-server 健康... (${i}/${retries})"
    sleep 3
    ((i++))
  done

  echo ""
  print_status
}

# ════════════════════════════════════════════════════════════════
# down — 停止服务
# ════════════════════════════════════════════════════════════════
cmd_down() {
  step "停止服务"
  docker compose down
  success "服务已停止"
}

# ════════════════════════════════════════════════════════════════
# restart — 重启服务
# ════════════════════════════════════════════════════════════════
cmd_restart() {
  local svc="${2:-}"
  if [[ -n "$svc" ]]; then
    step "重启服务: $svc"
    docker compose restart "$svc"
  else
    step "重启所有服务"
    docker compose restart
  fi
  success "重启完成"
}

# ════════════════════════════════════════════════════════════════
# logs — 查看日志
# ════════════════════════════════════════════════════════════════
cmd_logs() {
  local svc="${2:-}"
  if [[ -n "$svc" ]]; then
    docker compose logs -f --tail=100 "$svc"
  else
    docker compose logs -f --tail=100
  fi
}

# ════════════════════════════════════════════════════════════════
# status — 查看服务状态
# ════════════════════════════════════════════════════════════════
cmd_status() {
  print_status
}

print_status() {
  load_env
  local port="${OPENCLAW_GATEWAY_PORT:-18789}"
  local bridge_port="${BRIDGE_SERVER_PORT:-8080}"
  local token="${OPENCLAW_GATEWAY_TOKEN:-（未设置）}"

  echo ""
  echo -e "${BOLD}═══════════════════════════════════════${NC}"
  echo -e "${BOLD}  OpenClaw Stack 状态${NC}"
  echo -e "${BOLD}═══════════════════════════════════════${NC}"
  docker compose ps
  echo ""
  echo -e "${BOLD}访问地址：${NC}"
  echo -e "  OpenClaw Gateway WS:  ${CYAN}ws://localhost:${port}${NC}"
  echo -e "  bridge-server API:    ${CYAN}http://localhost:${bridge_port}${NC}"
  echo -e "  SSE 事件流:           ${CYAN}http://localhost:${bridge_port}/sse/events${NC}"
  echo -e "  WS 事件流:            ${CYAN}ws://localhost:${bridge_port}/ws/events${NC}"
  echo -e "  健康检查:             ${CYAN}http://localhost:${bridge_port}/health${NC}"
  echo -e "  API 文档:             ${CYAN}http://localhost:${bridge_port}/docs${NC}"
  echo ""
  echo -e "${BOLD}认证：${NC}"
  echo -e "  Gateway Token: ${YELLOW}${token}${NC}"
  echo ""
}

# ════════════════════════════════════════════════════════════════
# clean — 清理所有数据（危险）
# ════════════════════════════════════════════════════════════════
cmd_clean() {
  warn "这将删除所有容器、镜像和数据卷！"
  read -r -p "确认清理？(yes/N): " confirm
  if [[ "$confirm" != "yes" ]]; then
    info "已取消"
    exit 0
  fi
  docker compose down -v --rmi local
  success "清理完成"
}

# ════════════════════════════════════════════════════════════════
# token — 显示当前 Gateway Token
# ════════════════════════════════════════════════════════════════
cmd_token() {
  load_env
  echo "${OPENCLAW_GATEWAY_TOKEN:-（未设置，请先运行 ./deploy.sh setup）}"
}

# ════════════════════════════════════════════════════════════════
# channel — 添加聊天频道
# ════════════════════════════════════════════════════════════════
cmd_channel() {
  local channel="${2:-}"
  local token_arg="${3:-}"
  if [[ -z "$channel" ]]; then
    echo "用法: ./deploy.sh channel <telegram|discord|slack> [bot-token]"
    exit 1
  fi
  load_env
  if [[ -n "$token_arg" ]]; then
    docker compose run --rm openclaw-gateway \
      node openclaw.mjs channels add --channel "$channel" --token "$token_arg"
  else
    docker compose run --rm -it openclaw-gateway \
      node openclaw.mjs channels add --channel "$channel"
  fi
}

# ════════════════════════════════════════════════════════════════
# help
# ════════════════════════════════════════════════════════════════
cmd_help() {
  echo ""
  echo -e "${BOLD}用法: ./deploy.sh <命令> [参数]${NC}"
  echo ""
  echo "命令:"
  echo -e "  ${CYAN}setup${NC}              首次初始化（生成 token、创建目录、生成配置）"
  echo -e "  ${CYAN}up${NC}                 构建并启动所有服务"
  echo -e "  ${CYAN}down${NC}               停止所有服务"
  echo -e "  ${CYAN}restart [服务名]${NC}   重启服务（不填则重启全部）"
  echo -e "  ${CYAN}logs [服务名]${NC}      查看日志（不填则查看全部）"
  echo -e "  ${CYAN}status${NC}             查看服务状态和访问地址"
  echo -e "  ${CYAN}token${NC}              显示当前 Gateway Token"
  echo -e "  ${CYAN}channel <名> [token]${NC} 添加聊天频道（telegram/discord/slack）"
  echo -e "  ${CYAN}clean${NC}              清理所有容器和数据（危险）"
  echo ""
  echo "服务名:"
  echo "  openclaw-gateway   OpenClaw Gateway"
  echo "  bridge-server      Python FastAPI 桥接服务"
  echo ""
  echo "示例:"
  echo "  ./deploy.sh setup"
  echo "  ./deploy.sh up"
  echo "  ./deploy.sh logs bridge-server"
  echo "  ./deploy.sh restart openclaw-gateway"
  echo "  ./deploy.sh channel telegram xxxx:yyyyyyy"
  echo ""
}

# ════════════════════════════════════════════════════════════════
# 主入口
# ════════════════════════════════════════════════════════════════
CMD="${1:-help}"

case "$CMD" in
  setup)   cmd_setup "$@" ;;
  up)      cmd_up "$@" ;;
  down)    cmd_down "$@" ;;
  restart) cmd_restart "$@" ;;
  logs)    cmd_logs "$@" ;;
  status)  cmd_status ;;
  token)   cmd_token ;;
  channel) cmd_channel "$@" ;;
  clean)   cmd_clean ;;
  help|--help|-h) cmd_help ;;
  *)
    error "未知命令: $CMD"
    cmd_help
    exit 1
    ;;
esac
