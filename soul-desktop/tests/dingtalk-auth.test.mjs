import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildDingtalkState,
  isLikelyQrExpiredMessage,
  parseDingtalkState,
} from '../src/desktop/utils/dingtalk-auth.mjs'

test('buildDingtalkState and parseDingtalkState preserve redirect and org', () => {
  const state = buildDingtalkState({
    orgId: 'org-123',
    redirect: '/desktop/workspaces/abc/files',
  })

  assert.match(state, /^soulstore:/)
  assert.deepEqual(parseDingtalkState(state), {
    orgId: 'org-123',
    redirect: '/desktop/workspaces/abc/files',
  })
})

test('parseDingtalkState rejects invalid payloads', () => {
  assert.equal(parseDingtalkState(''), null)
  assert.equal(parseDingtalkState('other:abc'), null)
  assert.equal(parseDingtalkState('soulstore:not-valid-base64'), null)
})

test('isLikelyQrExpiredMessage detects common expiry markers', () => {
  assert.equal(isLikelyQrExpiredMessage('二维码已 expired, 请刷新'), true)
  assert.equal(isLikelyQrExpiredMessage('scan timeout'), true)
  assert.equal(isLikelyQrExpiredMessage('network error'), false)
})
