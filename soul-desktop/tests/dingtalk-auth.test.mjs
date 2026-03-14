import test from 'node:test'
import assert from 'node:assert/strict'

import {
  buildDingtalkAuthorizeUrl,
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

test('buildDingtalkAuthorizeUrl encodes redirect and state for browser auth flow', () => {
  const url = buildDingtalkAuthorizeUrl({
    appKey: 'ding-test-app',
    redirectUri: 'https://soul.example.com/login/callback',
    state: 'soulstore-desktop:test-state',
  })
  const parsed = new URL(url)

  assert.equal(parsed.origin, 'https://login.dingtalk.com')
  assert.equal(parsed.pathname, '/oauth2/auth')
  assert.equal(parsed.searchParams.get('client_id'), 'ding-test-app')
  assert.equal(parsed.searchParams.get('redirect_uri'), 'https://soul.example.com/login/callback')
  assert.equal(parsed.searchParams.get('state'), 'soulstore-desktop:test-state')
  assert.equal(parsed.searchParams.get('scope'), 'openid')
  assert.equal(parsed.searchParams.get('response_type'), 'code')
  assert.equal(parsed.searchParams.get('prompt'), 'consent')
})

test('isLikelyQrExpiredMessage detects common expiry markers', () => {
  assert.equal(isLikelyQrExpiredMessage('二维码已 expired, 请刷新'), true)
  assert.equal(isLikelyQrExpiredMessage('scan timeout'), true)
  assert.equal(isLikelyQrExpiredMessage('network error'), false)
})
