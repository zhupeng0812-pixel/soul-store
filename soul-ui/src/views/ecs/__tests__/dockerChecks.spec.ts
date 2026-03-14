import { describe, expect, it } from 'vitest'

import { formatDockerDaemonCheckDetail } from '../dockerChecks'

describe('formatDockerDaemonCheckDetail', () => {
  it('formats docker socket permission errors with a docker group hint', () => {
    const detail = formatDockerDaemonCheckDetail(
      'permission denied while trying to connect to the docker API at unix:///var/run/docker.sock',
      'ubuntu',
    )

    expect(detail).toContain('ubuntu')
    expect(detail).toContain('docker')
    expect(detail).toContain('usermod -aG docker ubuntu')
  })

  it('formats docker daemon unavailable errors', () => {
    const detail = formatDockerDaemonCheckDetail(
      'Cannot connect to the Docker daemon at unix:///var/run/docker.sock. Is the docker daemon running?',
      'root',
    )

    expect(detail).toContain('systemctl start docker')
  })

  it('falls back to a generic message when stderr is empty', () => {
    expect(formatDockerDaemonCheckDetail('', 'root')).toBe('Docker daemon 未运行')
  })
})
