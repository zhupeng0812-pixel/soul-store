import {
  canAccessShellFiles,
  compareShellsByAvailability,
  getShellAvailability,
} from '../utils/shellAvailability';

describe('shellAvailability', () => {
  test('treats online openclaw instances as available', () => {
    expect(
      getShellAvailability({
        shell_type: 'openclaw',
        deploy_status: 'online',
        bridge_connected: true,
      })
    ).toEqual({
      group: 'online',
      label: '在线',
      color: '#10b981',
    });
  });

  test('treats deployed openclaw instances with bridge offline as degraded', () => {
    expect(
      getShellAvailability({
        shell_type: 'openclaw',
        deploy_status: 'deployed',
        bridge_connected: false,
      })
    ).toEqual({
      group: 'degraded',
      label: '已部署，Bridge 离线',
      color: '#f59e0b',
    });
  });

  test('filters file access to online and deployed openclaw instances', () => {
    expect(canAccessShellFiles({ deploy_status: 'online', bridge_connected: true })).toBe(true);
    expect(canAccessShellFiles({ deploy_status: 'deployed', bridge_connected: false })).toBe(true);
    expect(canAccessShellFiles({ deploy_status: 'configuring', bridge_connected: false })).toBe(false);
  });

  test('sorts more available shells first', () => {
    const configuring = {
      shell_type: 'openclaw',
      id: '2',
      name: 'beta',
      deploy_status: 'configuring',
      updated_at: '2026-03-05T10:00:00Z',
    };
    const online = {
      shell_type: 'openclaw',
      id: '1',
      name: 'alpha',
      deploy_status: 'online',
      bridge_connected: true,
      updated_at: '2026-03-04T10:00:00Z',
    };

    expect([configuring, online].sort(compareShellsByAvailability)).toEqual([online, configuring]);
  });
});
