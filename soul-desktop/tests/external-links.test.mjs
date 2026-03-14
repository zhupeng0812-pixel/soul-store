import test from 'node:test'
import assert from 'node:assert/strict'

import {
  isAllowedInAppNavigation,
  normalizeSafeExternalUrl,
} from '../shared/external-links.mjs'

test('normalizeSafeExternalUrl allows http and https links', () => {
  assert.equal(normalizeSafeExternalUrl('https://example.com/docs?q=1'), 'https://example.com/docs?q=1')
  assert.equal(normalizeSafeExternalUrl('http://example.com/path'), 'http://example.com/path')
})

test('normalizeSafeExternalUrl rejects non-http protocols and relative app links', () => {
  assert.equal(normalizeSafeExternalUrl('javascript:alert(1)'), null)
  assert.equal(normalizeSafeExternalUrl('file:///tmp/test.txt'), null)
  assert.equal(normalizeSafeExternalUrl('/desktop/home', 'file:///app/dist/index.html#/desktop/home'), null)
})

test('isAllowedInAppNavigation allows the packaged app shell url', () => {
  const appEntryUrl = 'file:///C:/app/dist/index.html'

  assert.equal(isAllowedInAppNavigation('file:///C:/app/dist/index.html#/desktop/home', appEntryUrl), true)
  assert.equal(isAllowedInAppNavigation('file:///C:/app/dist/index.html?foo=bar', appEntryUrl), true)
  assert.equal(isAllowedInAppNavigation('https://example.com', appEntryUrl), false)
})

test('isAllowedInAppNavigation allows only the dev app origin and pathname', () => {
  const appEntryUrl = 'http://127.0.0.1:7175/#/desktop/home'

  assert.equal(isAllowedInAppNavigation('http://127.0.0.1:7175/#/desktop/settings', appEntryUrl), true)
  assert.equal(isAllowedInAppNavigation('http://127.0.0.1:7175/index.html#/desktop/home', appEntryUrl), false)
  assert.equal(isAllowedInAppNavigation('https://example.com', appEntryUrl), false)
})
