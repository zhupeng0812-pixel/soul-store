import test from 'node:test'
import assert from 'node:assert/strict'

import { bootScriptService } from '../src/lib/script-service-bootstrap.mjs'

test('bootScriptService passes through the provided script asset url', async () => {
  let receivedOptions = null

  await bootScriptService({
    scriptUrl: 'https://soulstore.ciqtek.com/assets/script-functions-entry.js',
    initScriptImpl: async (options) => {
      receivedOptions = options
    },
  })

  assert.equal(
    receivedOptions.scriptUrl,
    'https://soulstore.ciqtek.com/assets/script-functions-entry.js',
  )
  assert.equal(receivedOptions.onError, undefined)
})

test('bootScriptService passes through onError handler', async () => {
  let receivedOptions = null
  const onError = () => {}

  await bootScriptService({
    scriptUrl: 'https://soulstore.ciqtek.com/assets/script-functions-entry.js',
    onError,
    initScriptImpl: async (options) => {
      receivedOptions = options
    },
  })

  assert.equal(receivedOptions.onError, onError)
})
