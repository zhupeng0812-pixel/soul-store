#!/usr/bin/env bash
# 在 Linux 服务器上一键准备 SoulStore 开发环境：
# - 安装系统开发工具
# - 安装 uv / Node.js / npm
# - 可选安装 Docker
# - 安装项目内依赖

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_NODE_MAJOR="${NODE_MAJOR:-22}"
DEFAULT_PYTHON_VERSION="${PYTHON_VERSION:-3.12}"

PROFILE="server"
INSTALL_DOCKER=1
INSTALL_PROJECT_DEPS=1
TARGET_USER="${SUDO_USER:-$(id -un)}"

usage() {
  cat <<'EOF'
用法：
  bash scripts/bootstrap-dev-server.sh [options]

选项：
  --profile <server|full|toolchain>
      server: 安装服务器开发常用依赖（默认）
      full:    额外安装 soul-desktop / soul-mobile 依赖
      toolchain: 仅安装系统工具链，不安装项目依赖

  --skip-docker
      不安装 Docker / docker compose

  --skip-project-deps
      不安装仓库内依赖

  --help
      显示帮助

环境变量：
  NODE_MAJOR=22
  PYTHON_VERSION=3.12
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --profile)
      PROFILE="${2:-}"
      shift 2
      ;;
    --skip-docker)
      INSTALL_DOCKER=0
      shift
      ;;
    --skip-project-deps)
      INSTALL_PROJECT_DEPS=0
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      echo "ERROR: 未知参数: $1" >&2
      usage
      exit 1
      ;;
  esac
done

case "$PROFILE" in
  server|full|toolchain)
    ;;
  *)
    echo "ERROR: 不支持的 profile: $PROFILE" >&2
    exit 1
    ;;
esac

if [[ "$PROFILE" == "toolchain" ]]; then
  INSTALL_PROJECT_DEPS=0
fi

log() {
  echo "==> $*"
}

warn() {
  echo "WARN: $*" >&2
}

die() {
  echo "ERROR: $*" >&2
  exit 1
}

if [[ "$(uname -s)" != "Linux" ]]; then
  die "该脚本当前只支持 Linux 服务器"
fi

if [[ -f /etc/os-release ]]; then
  # shellcheck disable=SC1091
  source /etc/os-release
else
  die "无法识别当前系统，缺少 /etc/os-release"
fi

if command -v sudo >/dev/null 2>&1 && [[ "$(id -u)" -ne 0 ]]; then
  SUDO="sudo"
else
  SUDO=""
fi

run_as_root() {
  if [[ -n "$SUDO" ]]; then
    $SUDO "$@"
  else
    "$@"
  fi
}

append_shell_path_hint() {
  local shell_rc="$HOME/.bashrc"
  if [[ -n "${ZSH_VERSION:-}" ]]; then
    shell_rc="$HOME/.zshrc"
  fi
  if [[ -f "$shell_rc" ]] && grep -q 'HOME/.local/bin' "$shell_rc"; then
    return 0
  fi
  printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$shell_rc"
}

install_base_packages_debian() {
  run_as_root apt-get update -qq
  run_as_root apt-get install -y -qq \
    ca-certificates \
    curl \
    git \
    rsync \
    unzip \
    xz-utils \
    build-essential \
    pkg-config \
    libssl-dev \
    libffi-dev \
    python3 \
    python3-venv \
    python3-pip
}

install_base_packages_rpm() {
  local pm="$1"
  run_as_root "$pm" install -y \
    ca-certificates \
    curl \
    git \
    rsync \
    unzip \
    xz \
    gcc \
    gcc-c++ \
    make \
    pkgconf-pkg-config \
    openssl-devel \
    libffi-devel \
    python3 \
    python3-pip
}

install_node_debian() {
  if command -v node >/dev/null 2>&1; then
    return 0
  fi
  log "安装 Node.js ${DEFAULT_NODE_MAJOR}.x"
  curl -fsSL "https://deb.nodesource.com/setup_${DEFAULT_NODE_MAJOR}.x" | run_as_root bash -
  run_as_root apt-get install -y -qq nodejs
}

install_node_rpm() {
  if command -v node >/dev/null 2>&1; then
    return 0
  fi
  local pm="$1"
  log "安装 Node.js ${DEFAULT_NODE_MAJOR}.x"
  curl -fsSL "https://rpm.nodesource.com/setup_${DEFAULT_NODE_MAJOR}.x" | run_as_root bash -
  run_as_root "$pm" install -y nodejs
}

install_uv() {
  if command -v uv >/dev/null 2>&1; then
    log "uv 已存在: $(uv --version)"
    return 0
  fi
  log "安装 uv"
  curl -LsSf https://astral.sh/uv/install.sh | sh
  export PATH="$HOME/.local/bin:$PATH"
  append_shell_path_hint
}

install_python_runtime() {
  log "安装 / 校验 Python ${DEFAULT_PYTHON_VERSION}"
  export PATH="$HOME/.local/bin:$PATH"
  uv python install "$DEFAULT_PYTHON_VERSION"
}

install_docker_stack() {
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    log "Docker 已存在: $(docker --version)"
    return 0
  fi
  log "安装 Docker"
  curl -fsSL https://get.docker.com | run_as_root sh
  run_as_root systemctl enable docker
  run_as_root systemctl start docker
  if getent group docker >/dev/null 2>&1; then
    run_as_root usermod -aG docker "$TARGET_USER" || true
  fi
}

npm_install_project() {
  local dir="$1"
  [[ -f "$dir/package.json" ]] || return 0
  log "安装 Node 依赖: ${dir#$REPO_ROOT/}"
  (
    cd "$dir"
    if [[ -f package-lock.json ]]; then
      if ! npm ci; then
        warn "${dir#$REPO_ROOT/}: npm ci 失败，回退到 npm install"
        npm install
      fi
    else
      npm install
    fi
  )
}

uv_sync_project() {
  local dir="$1"
  [[ -f "$dir/pyproject.toml" ]] || return 0
  log "安装 Python 依赖: ${dir#$REPO_ROOT/}"
  (
    cd "$dir"
    uv sync --python "$DEFAULT_PYTHON_VERSION"
  )
}

log "准备系统基础依赖"
case "${ID:-}" in
  ubuntu|debian)
    install_base_packages_debian
    install_node_debian
    ;;
  almalinux|rocky|rhel|centos|anolis|alinux|fedora)
    if command -v dnf >/dev/null 2>&1; then
      install_base_packages_rpm dnf
      install_node_rpm dnf
    elif command -v yum >/dev/null 2>&1; then
      install_base_packages_rpm yum
      install_node_rpm yum
    else
      die "当前 RPM 系统缺少 dnf/yum"
    fi
    ;;
  *)
    die "当前脚本暂不支持该发行版: ${ID:-unknown}"
    ;;
esac

install_uv
install_python_runtime

if [[ "$INSTALL_DOCKER" -eq 1 ]]; then
  install_docker_stack
else
  log "跳过 Docker 安装"
fi

if [[ "$INSTALL_PROJECT_DEPS" -eq 1 ]]; then
  export PATH="$HOME/.local/bin:$PATH"
  log "开始安装仓库依赖 (profile=$PROFILE)"

  uv_sync_project "$REPO_ROOT/soulstore-core"
  uv_sync_project "$REPO_ROOT/soul-agent"
  uv_sync_project "$REPO_ROOT/soul-desktop/runtime-python"

  npm_install_project "$REPO_ROOT/soul-ui"
  npm_install_project "$REPO_ROOT/soul-bridge-plugin"

  if [[ "$PROFILE" == "full" ]]; then
    npm_install_project "$REPO_ROOT/soul-desktop"
    npm_install_project "$REPO_ROOT/soul-mobile"
  fi
else
  log "跳过项目依赖安装"
fi

echo
log "开发环境准备完成"
echo "仓库路径: $REPO_ROOT"
echo "profile: $PROFILE"
echo "python: $(python3 --version 2>/dev/null || true)"
echo "node:   $(node --version 2>/dev/null || true)"
echo "npm:    $(npm --version 2>/dev/null || true)"
echo "uv:     $(uv --version 2>/dev/null || true)"
if command -v docker >/dev/null 2>&1; then
  echo "docker: $(docker --version)"
fi
echo
echo "建议下一步："
echo "  1. 重新登录 shell，确保 ~/.local/bin 在 PATH 中"
echo "  2. 如安装了 Docker 且非 root 用户，重新登录使 docker group 生效"
echo "  3. 执行 bash scripts/dev-start.sh 或 bash scripts/deploy/init.sh"
