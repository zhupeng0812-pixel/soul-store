#!/usr/bin/env bash

set -euo pipefail

ROLE="worker"
INSTALL_DOCKER=1
PULL_IMAGES=1
PULL_POSTGRES_IMAGE=0
TARGET_USER="${SUDO_USER:-$(id -un)}"
NODE_MAJOR="${NODE_MAJOR:-22}"
PYTHON_VERSION="${PYTHON_VERSION:-3.12}"

SOULSTORE_ROOT="/opt/soulstore"
SOULSTORE_INSTANCES_DIR="$SOULSTORE_ROOT/instances"
SOULSTORE_PLUGIN_DIR="$SOULSTORE_ROOT/plugins/soul-bridge"
SOULSTORE_CACHE_DIR="$SOULSTORE_ROOT/cache"
SOULSTORE_IMAGE_CACHE_DIR="$SOULSTORE_CACHE_DIR/images"

usage() {
  cat <<'EOF'
用法：
  bash scripts/bootstrap-ecs-base.sh [options]

用途：
  初始化一台可复制的 ECS 基础服务器，用于 SoulStore Core 宿主机、
  OpenClaw worker 宿主机，或两者兼容的基础镜像模板。

选项：
  --role <worker|core|all>
      worker: 仅安装 OpenClaw / Docker 运行所需依赖（默认）
      core:   安装 Core 宿主机构建与部署工具链
      all:    同时具备 worker + core 能力

  --user <username>
      将用户加入 docker 组。默认当前 sudo 用户或当前用户。

  --skip-docker
      不安装 Docker / docker compose，也不执行镜像预拉取。

  --skip-image-pull
      安装 Docker，但跳过基础镜像预拉取。

  --pull-postgres-image
      额外拉取 postgres:16-alpine。默认关闭。

  --help
      显示帮助。

环境变量：
  NODE_MAJOR=22
  PYTHON_VERSION=3.12
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --role)
      ROLE="${2:-}"
      shift 2
      ;;
    --user)
      TARGET_USER="${2:-}"
      shift 2
      ;;
    --skip-docker)
      INSTALL_DOCKER=0
      shift
      ;;
    --skip-image-pull)
      PULL_IMAGES=0
      shift
      ;;
    --pull-postgres-image)
      PULL_POSTGRES_IMAGE=1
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

case "$ROLE" in
  worker|core|all)
    ;;
  *)
    echo "ERROR: 不支持的 role: $ROLE" >&2
    exit 1
    ;;
esac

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

target_home() {
  getent passwd "$TARGET_USER" | cut -d: -f6
}

run_as_target_user() {
  if [[ "$TARGET_USER" == "$(id -un)" ]]; then
    "$@"
    return
  fi
  run_as_root -u "$TARGET_USER" "$@"
}

target_shell_rc() {
  local home
  home="$(target_home)"
  if [[ -f "$home/.zshrc" ]]; then
    printf '%s\n' "$home/.zshrc"
  else
    printf '%s\n' "$home/.bashrc"
  fi
}

append_shell_path_hint() {
  local shell_rc
  shell_rc="$(target_shell_rc)"
  run_as_root touch "$shell_rc"
  if grep -q 'HOME/.local/bin' "$shell_rc"; then
    return 0
  fi
  printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' | run_as_root tee -a "$shell_rc" >/dev/null
}

install_common_packages_debian() {
  run_as_root apt-get update -qq
  run_as_root apt-get install -y -qq \
    ca-certificates \
    curl \
    git \
    rsync \
    jq \
    unzip \
    tar \
    gzip \
    xz-utils \
    vim \
    htop \
    python3
}

install_common_packages_rpm() {
  local pm="$1"
  run_as_root "$pm" install -y \
    ca-certificates \
    curl \
    git \
    rsync \
    jq \
    unzip \
    tar \
    gzip \
    xz \
    vim \
    htop \
    python3
}

install_core_packages_debian() {
  run_as_root apt-get install -y -qq \
    build-essential \
    pkg-config \
    libssl-dev \
    libffi-dev \
    python3-venv \
    python3-pip
}

install_core_packages_rpm() {
  local pm="$1"
  run_as_root "$pm" install -y \
    gcc \
    gcc-c++ \
    make \
    pkgconf-pkg-config \
    openssl-devel \
    libffi-devel \
    python3-pip
}

install_node_debian() {
  if command -v node >/dev/null 2>&1; then
    log "Node.js 已存在: $(node --version)"
    return 0
  fi
  log "安装 Node.js ${NODE_MAJOR}.x"
  curl -fsSL "https://deb.nodesource.com/setup_${NODE_MAJOR}.x" | run_as_root bash -
  run_as_root apt-get install -y -qq nodejs
}

install_node_rpm() {
  local pm="$1"
  if command -v node >/dev/null 2>&1; then
    log "Node.js 已存在: $(node --version)"
    return 0
  fi
  log "安装 Node.js ${NODE_MAJOR}.x"
  curl -fsSL "https://rpm.nodesource.com/setup_${NODE_MAJOR}.x" | run_as_root bash -
  run_as_root "$pm" install -y nodejs
}

install_uv() {
  if run_as_target_user env PATH="$(target_home)/.local/bin:$PATH" uv --version >/dev/null 2>&1; then
    log "uv 已存在"
    append_shell_path_hint
    return 0
  fi
  log "安装 uv"
  run_as_target_user bash -lc 'curl -LsSf https://astral.sh/uv/install.sh | sh'
  append_shell_path_hint
}

install_python_runtime() {
  log "安装 / 校验 Python ${PYTHON_VERSION}"
  run_as_target_user env PATH="$(target_home)/.local/bin:$PATH" uv python install "$PYTHON_VERSION"
}

install_docker_stack() {
  if command -v docker >/dev/null 2>&1 && docker compose version >/dev/null 2>&1; then
    log "Docker 已存在: $(docker --version)"
  else
    log "安装 Docker / docker compose"
    curl -fsSL https://get.docker.com | run_as_root sh
  fi

  run_as_root systemctl enable docker
  run_as_root systemctl start docker
  if getent group docker >/dev/null 2>&1; then
    run_as_root usermod -aG docker "$TARGET_USER" || true
  fi
}

configure_sysctl() {
  local sysctl_file="/etc/sysctl.d/99-soulstore-base.conf"
  log "写入系统参数: $sysctl_file"
  run_as_root tee "$sysctl_file" >/dev/null <<'EOF'
fs.inotify.max_user_instances = 1024
fs.inotify.max_user_watches = 524288
EOF
  run_as_root sysctl --system >/dev/null
}

configure_limits() {
  local limits_file="/etc/security/limits.d/99-soulstore-base.conf"
  log "写入文件句柄限制: $limits_file"
  run_as_root tee "$limits_file" >/dev/null <<'EOF'
* soft nofile 65535
* hard nofile 65535
root soft nofile 65535
root hard nofile 65535
EOF
}

create_runtime_dirs() {
  log "创建 SoulStore 运行目录"
  run_as_root mkdir -p \
    "$SOULSTORE_ROOT" \
    "$SOULSTORE_INSTANCES_DIR" \
    "$SOULSTORE_PLUGIN_DIR" \
    "$SOULSTORE_IMAGE_CACHE_DIR"
  run_as_root chmod 755 "$SOULSTORE_ROOT" "$SOULSTORE_INSTANCES_DIR" "$SOULSTORE_PLUGIN_DIR" "$SOULSTORE_CACHE_DIR" "$SOULSTORE_IMAGE_CACHE_DIR"
}

docker_pull_if_missing() {
  local image="$1"
  if docker image inspect "$image" >/dev/null 2>&1; then
    log "镜像已存在: $image"
    return 0
  fi
  log "拉取镜像: $image"
  docker pull "$image"
}

pull_base_images() {
  docker_pull_if_missing "ghcr.io/openclaw/openclaw:latest"
  docker_pull_if_missing "ghcr.io/astral-sh/uv:python3.12-bookworm-slim"
  if [[ "$PULL_POSTGRES_IMAGE" == "1" ]]; then
    docker_pull_if_missing "postgres:16-alpine"
  fi
}

print_summary() {
  cat <<EOF

初始化完成。

角色: $ROLE
目标用户: $TARGET_USER

目录:
  - $SOULSTORE_ROOT
  - $SOULSTORE_INSTANCES_DIR
  - $SOULSTORE_PLUGIN_DIR
  - $SOULSTORE_IMAGE_CACHE_DIR

已安装 / 校验:
  - 通用工具: git curl rsync jq unzip tar gzip python3
EOF

  if [[ "$ROLE" == "core" || "$ROLE" == "all" ]]; then
    cat <<EOF
  - Core 工具链: Node.js ${NODE_MAJOR}.x, uv, Python ${PYTHON_VERSION}
EOF
  fi

  if [[ "$INSTALL_DOCKER" == "1" ]]; then
    cat <<EOF
  - Docker: $(docker --version)
  - Docker Compose: $(docker compose version --short 2>/dev/null || docker compose version)
EOF
  fi

  cat <<'EOF'

建议下一步:
  1. 如果这是 Core 宿主机，克隆仓库后执行:
       bash scripts/deploy/init.sh
       bash scripts/deploy/build-release.sh
       bash scripts/deploy/activate-release.sh
       bash scripts/deploy/start.sh
  2. 如果这是 OpenClaw worker 宿主机，在 SoulStore 后台注册 ECS，并填写 SSH 信息。
  3. 准备做模板克隆前，先确认:
       - docker ps 正常
       - docker compose version 正常
       - /opt/soulstore 目录存在
       - 安全组 / 防火墙策略符合角色需求

注意:
  - soul-agent:latest 不是公共镜像，不在这里预拉；首次部署时由 Core 构建或导入。
  - 如果 worker 通过公网回连 Core，请确保 Core 的 8000 端口可达，且 SOULSTORE_BRIDGE_WS_URL_PUBLIC 已正确配置。
EOF
}

log "安装基础包"
case "${ID:-}" in
  ubuntu|debian)
    install_common_packages_debian
    if [[ "$ROLE" == "core" || "$ROLE" == "all" ]]; then
      install_core_packages_debian
      install_node_debian
    fi
    ;;
  almalinux|rocky|rhel|centos|anolis|alinux|fedora)
    if command -v dnf >/dev/null 2>&1; then
      install_common_packages_rpm dnf
      if [[ "$ROLE" == "core" || "$ROLE" == "all" ]]; then
        install_core_packages_rpm dnf
        install_node_rpm dnf
      fi
    elif command -v yum >/dev/null 2>&1; then
      install_common_packages_rpm yum
      if [[ "$ROLE" == "core" || "$ROLE" == "all" ]]; then
        install_core_packages_rpm yum
        install_node_rpm yum
      fi
    else
      die "未找到 dnf / yum，无法安装 RPM 系依赖"
    fi
    ;;
  *)
    die "当前系统暂不支持: ${ID:-unknown}"
    ;;
esac

if [[ "$ROLE" == "core" || "$ROLE" == "all" ]]; then
  install_uv
  install_python_runtime
fi

configure_sysctl
configure_limits
create_runtime_dirs

if [[ "$INSTALL_DOCKER" == "1" ]]; then
  install_docker_stack
  if [[ "$PULL_IMAGES" == "1" ]]; then
    pull_base_images
  fi
else
  warn "已跳过 Docker 安装"
fi

print_summary
