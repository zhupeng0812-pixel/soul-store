import test from 'node:test'
import assert from 'node:assert/strict'
import {
  deriveRemoteUploadDir,
  isFatalRemoteWorkspaceError,
  isRecoverableRemoteRequestListError,
  normalizeDesktopErrorMessage,
  normalizeRemoteInstanceId,
  resolveRemoteSessionId,
  resolveRemoteSessionKey,
  shouldDisplayRemoteRequest,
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
