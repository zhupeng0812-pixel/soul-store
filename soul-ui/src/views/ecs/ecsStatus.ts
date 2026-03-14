import type { EcsResourceStats } from '../../api/monitoring'

export function inferEcsStatusFromStats(
  stats: Pick<EcsResourceStats, 'error'>,
): string {
  return stats.error ? 'stopped' : 'running'
}

export function getEcsStatusTagType(status: string):
  | 'success'
  | 'error'
  | 'warning'
  | 'default' {
  if (status === 'running') return 'success'
  if (['stopped', 'offline', 'unreachable', 'failed', 'error'].includes(status)) {
    return 'error'
  }
  if (status === 'unknown') return 'warning'
  return 'default'
}
