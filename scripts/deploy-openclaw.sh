#!/usr/bin/env bash
# OpenClaw 实例部署管理脚本（CLI 工具，调用 Core API）
# 用法: ./deploy-openclaw.sh <command> [options]
set -euo pipefail

CORE_API="${SOULSTORE_CORE_API:-http://localhost:8000/api/v1}"
TOKEN="${SOULSTORE_TOKEN:-}"

if [ -z "$TOKEN" ]; then
  echo "Error: SOULSTORE_TOKEN 环境变量未设置"
  echo "用法: SOULSTORE_TOKEN=<your-token> ./deploy-openclaw.sh <command> [args]"
  exit 1
fi

AUTH_HEADER="Authorization: Bearer $TOKEN"

api() {
  local method=$1 path=$2
  shift 2
  curl -sS -X "$method" \
    -H "$AUTH_HEADER" \
    -H "Content-Type: application/json" \
    "$CORE_API$path" "$@"
}

cmd_list() {
  echo "==> 列出所有 OpenClaw 实例"
  api GET "/shells/openclaw/list" | python3 -m json.tool
}

cmd_detail() {
  local id=$1
  echo "==> 实例详情: $id"
  api GET "/shells/openclaw/$id" | python3 -m json.tool
}

cmd_create() {
  local name=$1 ecs_id=$2
  local model_provider=${3:-anthropic}
  local model_name=${4:-anthropic/claude-sonnet-4-20250514}

  echo "==> 创建实例: $name (ECS: $ecs_id)"
  api POST "/shells/openclaw" \
    -d "{\"name\":\"$name\",\"ecs_id\":\"$ecs_id\",\"model_provider\":\"$model_provider\",\"model_name\":\"$model_name\"}" \
    | python3 -m json.tool
}

cmd_deploy() {
  local id=$1
  echo "==> 部署实例: $id"
  api POST "/shells/openclaw/$id/deploy" | python3 -m json.tool
}

cmd_stop() {
  local id=$1
  echo "==> 停止实例: $id"
  api POST "/shells/openclaw/$id/stop" | python3 -m json.tool
}

cmd_restart() {
  local id=$1
  echo "==> 重启实例: $id"
  api POST "/shells/openclaw/$id/restart" | python3 -m json.tool
}

cmd_logs() {
  local id=$1
  local lines=${2:-100}
  echo "==> 实例日志: $id (最近 $lines 行)"
  api GET "/shells/openclaw/$id/logs?lines=$lines" | python3 -c "import sys,json; print(json.load(sys.stdin).get('logs',''))"
}

cmd_status() {
  echo "==> 所有实例状态"
  api GET "/shells/openclaw/list" | python3 -c "
import sys, json
data = json.load(sys.stdin)
print(f'{'ID':<40} {'名称':<20} {'部署':<12} {'Bridge':<8}')
print('-' * 80)
for i in data:
    bridge = '在线' if i.get('bridge_connected') else '离线'
    print(f'{i[\"id\"]:<40} {i[\"name\"]:<20} {i[\"deploy_status\"]:<12} {bridge:<8}')
"
}

usage() {
  cat <<EOF
OpenClaw 实例部署管理工具

用法: ./deploy-openclaw.sh <command> [args]

命令:
  list                              列出所有实例
  status                            查看所有实例状态（简表）
  detail    <instance_id>           查看实例详情
  create    <name> <ecs_id> [provider] [model]  创建实例
  deploy    <instance_id>           部署实例
  stop      <instance_id>           停止实例
  restart   <instance_id>           重启实例
  logs      <instance_id> [lines]   查看容器日志

环境变量:
  SOULSTORE_CORE_API   Core API 地址 (默认: http://localhost:8000/api/v1)
  SOULSTORE_TOKEN      认证 token (必须)
EOF
}

case "${1:-}" in
  list)    cmd_list ;;
  status)  cmd_status ;;
  detail)  cmd_detail "${2:?需要 instance_id}" ;;
  create)  cmd_create "${2:?需要 name}" "${3:?需要 ecs_id}" "${4:-}" "${5:-}" ;;
  deploy)  cmd_deploy "${2:?需要 instance_id}" ;;
  stop)    cmd_stop "${2:?需要 instance_id}" ;;
  restart) cmd_restart "${2:?需要 instance_id}" ;;
  logs)    cmd_logs "${2:?需要 instance_id}" "${3:-100}" ;;
  *)       usage ;;
esac
