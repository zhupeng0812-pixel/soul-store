const DOCKER_SOCKET_PERMISSION_RE = /permission denied while trying to connect to the docker api .*docker\.sock/i
const DOCKER_DAEMON_DOWN_RE = /cannot connect to the docker daemon/i

export function formatDockerDaemonCheckDetail(stderr: string, username: string): string {
  const detail = stderr.trim()
  const sshUser = username.trim() || '当前 SSH 用户'

  if (!detail) {
    return 'Docker daemon 未运行'
  }

  if (DOCKER_SOCKET_PERMISSION_RE.test(detail)) {
    return `SSH 用户「${sshUser}」没有 Docker 权限，请执行 sudo usermod -aG docker ${sshUser} 后重新登录`
  }

  if (DOCKER_DAEMON_DOWN_RE.test(detail)) {
    return 'Docker 服务未启动，请先执行 sudo systemctl start docker'
  }

  return detail
}
