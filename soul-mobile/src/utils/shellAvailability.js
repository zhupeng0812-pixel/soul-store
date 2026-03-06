export const SHELL_GROUPS = [
  { key: 'online', title: '在线可用' },
  { key: 'degraded', title: '已部署待检查' },
  { key: 'configuring', title: '部署中 / 准备中' },
  { key: 'offline', title: '离线 / 异常' },
  { key: 'other', title: '其他状态' },
];

const GROUP_ORDER = SHELL_GROUPS.reduce((acc, group, index) => {
  acc[group.key] = index;
  return acc;
}, {});

export function getShellAvailability(shell = {}) {
  const shellType = shell.shell_type || 'generic';
  const healthStatus = shell.health?.status || 'unknown';
  const deployStatus = shell.deploy_status || '';

  if (shellType === 'openclaw') {
    if (deployStatus === 'online' || shell.bridge_connected) {
      return {
        group: 'online',
        label: '在线',
        color: '#10b981',
      };
    }

    if (deployStatus === 'deployed') {
      return {
        group: 'degraded',
        label: '已部署，Bridge 离线',
        color: '#f59e0b',
      };
    }

    if (['connecting', 'configuring', 'deploying', 'pending', 'needs_redeploy'].includes(deployStatus)) {
      return {
        group: 'configuring',
        label: '部署中',
        color: '#3b82f6',
      };
    }

    if (deployStatus === 'failed') {
      return {
        group: 'offline',
        label: '部署失败',
        color: '#ef4444',
      };
    }

    if (deployStatus === 'stopped') {
      return {
        group: 'offline',
        label: '已停止',
        color: '#6b7280',
      };
    }

    return {
      group: 'other',
      label: deployStatus || '状态未知',
      color: '#6b7280',
    };
  }

  if (['online', 'healthy', 'running'].includes(healthStatus)) {
    return {
      group: 'online',
      label: '在线',
      color: '#10b981',
    };
  }

  if (['degraded', 'warning', 'disconnected'].includes(healthStatus)) {
    return {
      group: 'degraded',
      label: healthStatus,
      color: '#f59e0b',
    };
  }

  if (['pending', 'configuring', 'starting'].includes(healthStatus)) {
    return {
      group: 'configuring',
      label: healthStatus,
      color: '#3b82f6',
    };
  }

  if (['offline', 'failed', 'stopped', 'error'].includes(healthStatus)) {
    return {
      group: 'offline',
      label: healthStatus,
      color: '#ef4444',
    };
  }

  return {
    group: 'other',
    label: healthStatus,
    color: '#6b7280',
  };
}

export function getShellGroup(shell = {}) {
  return getShellAvailability(shell).group;
}

export function compareShells(a, b) {
  const timeA = new Date(a.updated_at || a.created_at || 0).getTime();
  const timeB = new Date(b.updated_at || b.created_at || 0).getTime();

  if (timeA !== timeB) {
    return timeB - timeA;
  }

  return (a.name || '').localeCompare(b.name || '', 'zh-Hans-CN');
}

export function compareShellsByAvailability(a, b) {
  const availabilityA = getShellAvailability(a);
  const availabilityB = getShellAvailability(b);
  const groupOrderA = GROUP_ORDER[availabilityA.group] ?? Number.MAX_SAFE_INTEGER;
  const groupOrderB = GROUP_ORDER[availabilityB.group] ?? Number.MAX_SAFE_INTEGER;

  if (groupOrderA !== groupOrderB) {
    return groupOrderA - groupOrderB;
  }

  if (Boolean(a.bridge_connected) !== Boolean(b.bridge_connected)) {
    return a.bridge_connected ? -1 : 1;
  }

  return compareShells(a, b);
}

export function canAccessShellFiles(shell = {}) {
  const availability = getShellAvailability({ shell_type: 'openclaw', ...shell });
  return availability.group === 'online' || availability.group === 'degraded';
}
