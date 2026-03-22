import test from 'node:test'
import assert from 'node:assert/strict'
import {
  describeRemoteWorkspaceSessionMismatch,
  deriveRemoteUploadDir,
  filterRemoteWorkspacesForSession,
  findRemoteWorkspaceForSession,
  isFatalRemoteWorkspaceError,
  isRecoverableRemoteRequestListError,
  matchesRemoteWorkspaceSession,
  normalizeDesktopErrorMessage,
  normalizeRemoteInstanceId,
  normalizeRemoteServerOrigin,
  resolveRemoteSessionId,
  resolveRemoteSessionKey,
  shouldBypassSilentRemoteOfficeSaveError,
  shouldDisplayRemoteRequest,
  unwrapRemoteCollectionItems,
  unwrapRemoteCollectionTotal,
} from '../src/desktop/utils/remote-workspace.mjs'

test('deriveRemoteUploadDir prefers selected directory and falls back to parent directory', () => {
  assert.equal(deriveRemoteUploadDir(null, 'workspace-root'), 'workspace-root')
  assert.equal(
    deriveRemoteUploadDir({ isDir: true, relativePath: 'docs/specs' }, ''),
    'docs/specs',
  )
  assert.equal(
    deriveRemoteUploadDir({ isDir: false, relativePath: 'docs/specs/brief.md' }, ''),
    'docs/specs',
  )
})

test('remote session helpers map between local session ids and backend session keys', () => {
  const sessions = [
    { sessionId: 'local-1', backendSessionKey: 'remote-a' },
    { sessionId: 'local-2', backendSessionKey: 'remote-b' },
  ]

  assert.equal(resolveRemoteSessionKey('local-2', sessions), 'remote-b')
  assert.equal(resolveRemoteSessionId('remote-a', sessions), 'local-1')
  assert.equal(resolveRemoteSessionKey('missing', sessions), '')
  assert.equal(resolveRemoteSessionId('missing', sessions), null)
})

test('normalizeRemoteInstanceId strips transport prefixes used in remote payloads', () => {
  assert.equal(normalizeRemoteInstanceId('urn:uuid:abc-123'), 'abc-123')
  assert.equal(normalizeRemoteInstanceId('$abc-123'), 'abc-123')
  assert.equal(normalizeRemoteInstanceId('  urn:uuid:$abc-123  '), 'abc-123')
  assert.equal(normalizeRemoteInstanceId(null), '')
})

test('unwrapRemoteCollectionItems accepts array and wrapped list payloads', () => {
  const items = [{ id: 'workspace-1' }]

  assert.deepEqual(unwrapRemoteCollectionItems(items), items)
  assert.deepEqual(unwrapRemoteCollectionItems({ items }), items)
  assert.deepEqual(unwrapRemoteCollectionItems({ results: items }), items)
  assert.deepEqual(unwrapRemoteCollectionItems({ data: items }), items)
  assert.deepEqual(unwrapRemoteCollectionItems({ total: 1 }), [])
  assert.deepEqual(unwrapRemoteCollectionItems(null), [])
})

test('unwrapRemoteCollectionTotal prefers explicit totals and falls back to current item count', () => {
  const items = [{ id: 'workspace-1' }, { id: 'workspace-2' }]

  assert.equal(unwrapRemoteCollectionTotal(items), 2)
  assert.equal(unwrapRemoteCollectionTotal({ total: 48, items }), 48)
  assert.equal(unwrapRemoteCollectionTotal({ items }), 2)
  assert.equal(unwrapRemoteCollectionTotal({ results: items }), 2)
  assert.equal(unwrapRemoteCollectionTotal({ data: items }), 2)
  assert.equal(unwrapRemoteCollectionTotal(null), 0)
})

test('remote workspace session matching honors current server and account scope', () => {
  const workspace = {
    workspaceType: 'remote_shell',
    remoteInstanceId: 'instance-1',
    serverOrigin: 'http://121.40.85.95:8000/',
    accountId: 'account-a',
  }

  assert.equal(normalizeRemoteServerOrigin('http://121.40.85.95:8000/'), 'http://121.40.85.95:8000')
  assert.equal(
    matchesRemoteWorkspaceSession(workspace, {
      serverOrigin: 'http://121.40.85.95:8000',
      accountId: 'account-a',
    }),
    true,
  )
  assert.equal(
    matchesRemoteWorkspaceSession(workspace, {
      serverOrigin: 'http://soulstore.ciqtek.com',
      accountId: 'account-a',
    }),
    false,
  )
  assert.equal(
    matchesRemoteWorkspaceSession(workspace, {
      serverOrigin: 'http://121.40.85.95:8000',
      accountId: 'account-b',
    }),
    false,
  )
})

test('findRemoteWorkspaceForSession ignores cached instances from other servers', () => {
  const workspaces = [
    {
      workspaceId: 'workspace-old',
      workspaceType: 'remote_shell',
      remoteInstanceId: 'instance-1',
      serverOrigin: 'http://119.45.132.93:8000',
      accountId: 'account-a',
    },
    {
      workspaceId: 'workspace-current',
      workspaceType: 'remote_shell',
      remoteInstanceId: 'instance-1',
      serverOrigin: 'http://121.40.85.95:8000',
      accountId: 'account-a',
    },
  ]

  assert.equal(
    findRemoteWorkspaceForSession(workspaces, 'instance-1', {
      serverOrigin: 'http://121.40.85.95:8000',
      accountId: 'account-a',
    })?.workspaceId,
    'workspace-current',
  )
  assert.equal(
    findRemoteWorkspaceForSession(workspaces, 'instance-1', {
      serverOrigin: 'http://soulstore.ciqtek.com',
      accountId: 'account-a',
    }),
    null,
  )
})

test('describeRemoteWorkspaceSessionMismatch explains server and account mismatch', () => {
  const workspace = {
    workspaceType: 'remote_shell',
    remoteInstanceId: 'instance-1',
    serverOrigin: 'http://119.45.132.93:8000',
    accountId: 'account-a',
  }

  assert.equal(
    describeRemoteWorkspaceSessionMismatch(workspace, {
      serverOrigin: 'http://121.40.85.95:8000',
      accountId: 'account-a',
    }),
    '当前云端已连接 http://121.40.85.95:8000，但该远程工作区属于 http://119.45.132.93:8000。请切换到对应服务地址后再试。',
  )
  assert.equal(
    describeRemoteWorkspaceSessionMismatch(workspace, {
      serverOrigin: 'http://119.45.132.93:8000',
      accountId: 'account-b',
    }),
    '当前云端账号与该远程工作区绑定账号不一致，请切换到对应账号后再试。',
  )
})

test('shouldDisplayRemoteRequest hides fulfilled requests and keeps in-progress or failed ones', () => {
  assert.equal(shouldDisplayRemoteRequest('pending_review'), true)
  assert.equal(shouldDisplayRemoteRequest('approved'), true)
  assert.equal(shouldDisplayRemoteRequest('provisioning'), true)
  assert.equal(shouldDisplayRemoteRequest('failed'), true)
  assert.equal(shouldDisplayRemoteRequest('rejected'), true)
  assert.equal(shouldDisplayRemoteRequest('cancelled'), true)
  assert.equal(shouldDisplayRemoteRequest('fulfilled'), false)
})

test('isFatalRemoteWorkspaceError identifies permission and not found cases', () => {
  assert.equal(
    isFatalRemoteWorkspaceError('\u4f60\u6ca1\u6709\u6743\u9650\u8bbf\u95ee\u8be5\u8fdc\u7a0b\u8d44\u6e90'),
    true,
  )
  assert.equal(
    isFatalRemoteWorkspaceError(
      '\u8fdc\u7a0b\u8d44\u6e90\u4e0d\u5b58\u5728\u6216\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1',
    ),
    true,
  )
  assert.equal(
    isFatalRemoteWorkspaceError(
      "Error invoking remote method 'desktop:cloud:list-workspaces': Error: \u8fdc\u7a0b\u8d44\u6e90\u4e0d\u5b58\u5728\u6216\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1",
    ),
    true,
  )
  assert.equal(
    isFatalRemoteWorkspaceError(
      '\u5f53\u524d\u4e91\u7aef\u5df2\u8fde\u63a5 http://121.40.85.95:8000\uff0c\u4f46\u8be5\u8fdc\u7a0b\u5de5\u4f5c\u533a\u5c5e\u4e8e http://119.45.132.93:8000\u3002\u8bf7\u5207\u6362\u5230\u5bf9\u5e94\u670d\u52a1\u5730\u5740\u540e\u518d\u8bd5\u3002',
    ),
    true,
  )
  assert.equal(
    isFatalRemoteWorkspaceError(
      '\u5f53\u524d\u4e91\u7aef\u8d26\u53f7\u4e0e\u8be5\u8fdc\u7a0b\u5de5\u4f5c\u533a\u7ed1\u5b9a\u8d26\u53f7\u4e0d\u4e00\u81f4\uff0c\u8bf7\u5207\u6362\u5230\u5bf9\u5e94\u8d26\u53f7\u540e\u518d\u8bd5\u3002',
    ),
    true,
  )
  assert.equal(
    isFatalRemoteWorkspaceError('\u8fdc\u7a0b\u5b9e\u4f8b\u79bb\u7ebf\u6216\u6865\u63a5\u672a\u8fde\u63a5'),
    false,
  )
  assert.equal(
    isFatalRemoteWorkspaceError('\u767b\u5f55\u5df2\u8fc7\u671f\uff0c\u8bf7\u91cd\u65b0\u767b\u5f55'),
    false,
  )
})

test('normalizeDesktopErrorMessage strips Electron invoke wrapper', () => {
  assert.equal(
    normalizeDesktopErrorMessage(
      "Error invoking remote method 'desktop:cloud:list-instance-requests': Error: \u8fdc\u7a0b\u8d44\u6e90\u4e0d\u5b58\u5728\u6216\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1",
    ),
    '\u8fdc\u7a0b\u8d44\u6e90\u4e0d\u5b58\u5728\u6216\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1',
  )
  assert.equal(
    normalizeDesktopErrorMessage(
      new Error('Error: \u767b\u5f55\u5df2\u8fc7\u671f\uff0c\u8bf7\u91cd\u65b0\u767b\u5f55'),
    ),
    '\u767b\u5f55\u5df2\u8fc7\u671f\uff0c\u8bf7\u91cd\u65b0\u767b\u5f55',
  )
})

test('isRecoverableRemoteRequestListError treats missing request history as optional', () => {
  assert.equal(
    isRecoverableRemoteRequestListError(
      '\u8fdc\u7a0b\u8d44\u6e90\u4e0d\u5b58\u5728\u6216\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1',
    ),
    true,
  )
  assert.equal(
    isRecoverableRemoteRequestListError(
      "Error invoking remote method 'desktop:cloud:list-instance-requests': Error: \u8fdc\u7a0b\u8d44\u6e90\u4e0d\u5b58\u5728\u6216\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1",
    ),
    true,
  )
  assert.equal(
    isRecoverableRemoteRequestListError('\u4f60\u6ca1\u6709\u6743\u9650\u8bbf\u95ee\u8be5\u8fdc\u7a0b\u8d44\u6e90'),
    false,
  )
})

test('shouldBypassSilentRemoteOfficeSaveError only bypasses fatal access errors during silent saves', () => {
  assert.equal(
    shouldBypassSilentRemoteOfficeSaveError(
      "Error invoking remote method 'desktop:cloud:force-save-office-document': Error: \u8fdc\u7a0b\u8d44\u6e90\u4e0d\u5b58\u5728\u6216\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1",
      { silent: true },
    ),
    true,
  )
  assert.equal(
    shouldBypassSilentRemoteOfficeSaveError(
      '\u4f60\u6ca1\u6709\u6743\u9650\u8bbf\u95ee\u8be5\u8fdc\u7a0b\u8d44\u6e90',
      { silent: true },
    ),
    true,
  )
  assert.equal(
    shouldBypassSilentRemoteOfficeSaveError(
      '\u8fdc\u7a0b\u5b9e\u4f8b\u79bb\u7ebf\u6216\u6865\u63a5\u672a\u8fde\u63a5',
      { silent: true },
    ),
    false,
  )
  assert.equal(
    shouldBypassSilentRemoteOfficeSaveError(
      '\u8fdc\u7a0b\u8d44\u6e90\u4e0d\u5b58\u5728\u6216\u5f53\u524d\u8d26\u53f7\u4e0d\u53ef\u89c1',
      { silent: false },
    ),
    false,
  )
})


test('filterRemoteWorkspacesForSession removes workspaces from other servers or accounts', () => {
  const workspaces = [
    {
      workspaceId: 'workspace-old',
      workspaceType: 'remote_shell',
      remoteInstanceId: 'instance-1',
      serverOrigin: 'http://119.45.132.93:8000',
      accountId: 'account-a',
    },
    {
      workspaceId: 'workspace-current',
      workspaceType: 'remote_shell',
      remoteInstanceId: 'instance-2',
      serverOrigin: 'http://121.40.85.95:8000',
      accountId: 'account-a',
    },
    {
      workspaceId: 'workspace-other-account',
      workspaceType: 'remote_shell',
      remoteInstanceId: 'instance-3',
      serverOrigin: 'http://121.40.85.95:8000',
      accountId: 'account-b',
    },
  ]

  assert.deepEqual(
    filterRemoteWorkspacesForSession(workspaces, {
      serverOrigin: 'http://121.40.85.95:8000',
      accountId: 'account-a',
    }).map((item) => item.workspaceId),
    ['workspace-current'],
  )
})
