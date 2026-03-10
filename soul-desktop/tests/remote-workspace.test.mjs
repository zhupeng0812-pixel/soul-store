import test from 'node:test'
import assert from 'node:assert/strict'
import {
  deriveRemoteUploadDir,
  isFatalRemoteWorkspaceError,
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
  assert.equal(isFatalRemoteWorkspaceError('你没有权限访问该远程资源'), true)
  assert.equal(isFatalRemoteWorkspaceError('远程资源不存在或当前账号不可见'), true)
  assert.equal(isFatalRemoteWorkspaceError('远程实例离线或桥接未连接'), false)
  assert.equal(isFatalRemoteWorkspaceError('登录已过期，请重新登录'), false)
})
