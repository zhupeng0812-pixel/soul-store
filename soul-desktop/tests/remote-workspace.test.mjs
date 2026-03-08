import test from 'node:test'
import assert from 'node:assert/strict'
import {
  deriveRemoteUploadDir,
  isFatalRemoteWorkspaceError,
  resolveRemoteSessionId,
  resolveRemoteSessionKey,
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

test('isFatalRemoteWorkspaceError identifies permission and not found cases', () => {
  assert.equal(isFatalRemoteWorkspaceError('你没有权限访问该远程资源'), true)
  assert.equal(isFatalRemoteWorkspaceError('远程资源不存在或当前账号不可见'), true)
  assert.equal(isFatalRemoteWorkspaceError('远程实例离线或桥接未连接'), false)
  assert.equal(isFatalRemoteWorkspaceError('登录已过期，请重新登录'), false)
})
