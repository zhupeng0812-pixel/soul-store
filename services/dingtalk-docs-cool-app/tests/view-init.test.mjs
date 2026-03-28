import test from 'node:test'
import assert from 'node:assert/strict'

import {
  isDingTalkDocsViewRuntimeName,
  initViewIfRuntimeAvailable,
} from '../src/lib/view-init.mjs'

test('isDingTalkDocsViewRuntimeName detects workbook sidebar runtime names', () => {
  assert.equal(
    isDingTalkDocsViewRuntimeName('workbook|bcc7c822-b857-4cf4-96de-0c6efd47ddb9|sidebar|1|0.0.2'),
    true,
  )
})

test('isDingTalkDocsViewRuntimeName rejects ordinary window names', () => {
  assert.equal(isDingTalkDocsViewRuntimeName(''), false)
  assert.equal(isDingTalkDocsViewRuntimeName('soul-docs-sidebar'), false)
})

test('initViewIfRuntimeAvailable skips initView outside DingTalk docs runtime', () => {
  let called = false
  const errors = []

  const result = initViewIfRuntimeAvailable({
    windowName: 'plain-window',
    initViewImpl() {
      called = true
    },
    onError(error) {
      errors.push(error)
    },
  })

  assert.equal(called, false)
  assert.deepEqual(errors, [])
  assert.deepEqual(result, {
    initialized: false,
    skipped: true,
  })
})

test('initViewIfRuntimeAvailable calls initView when runtime name matches', () => {
  let payload = null

  const result = initViewIfRuntimeAvailable({
    windowName: 'workbook|bcc7c822-b857-4cf4-96de-0c6efd47ddb9|sidebar|1|0.0.2',
    initViewImpl(options) {
      payload = options
    },
  })

  assert.equal(typeof payload?.onError, 'function')
  assert.deepEqual(result, {
    initialized: true,
    skipped: false,
  })
})
