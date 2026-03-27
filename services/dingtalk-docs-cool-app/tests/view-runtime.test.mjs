import test from 'node:test'
import assert from 'node:assert/strict'

import {
  readExecutorBootstrapFromInput,
  readExecutorBootstrapFromUrl,
  resolveExecutorHandoff,
} from '../src/lib/view-runtime.mjs'

function jsonResponse(payload) {
  return {
    async json() {
      return payload
    },
  }
}

test('readExecutorBootstrapFromUrl prefers launch_token when present', () => {
  const bootstrap = readExecutorBootstrapFromUrl(
    'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-001',
  )

  assert.deepEqual(bootstrap, {
    launchToken: 'launch-token-001',
    exchangeUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
    handoff: null,
  })
})

test('readExecutorBootstrapFromInput parses launch_url', () => {
  const bootstrap = readExecutorBootstrapFromInput(
    'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-002',
    'https://cool-app.example.com/view.html',
  )

  assert.deepEqual(bootstrap, {
    launchToken: 'launch-token-002',
    exchangeUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
    handoff: null,
  })
})

test('readExecutorBootstrapFromInput treats bare value as launch_token', () => {
  const bootstrap = readExecutorBootstrapFromInput(
    'launch-token-003',
    'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html',
  )

  assert.deepEqual(bootstrap, {
    launchToken: 'launch-token-003',
    exchangeUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
    handoff: null,
  })
})

test('resolveExecutorHandoff exchanges launch_token for handoff payload', async () => {
  const requests = []

  const handoff = await resolveExecutorHandoff({
    urlLike:
      'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-001',
    fetchImpl: async (url, options = {}) => {
      requests.push({ url, options })
      return jsonResponse({
        ok: true,
        data: {
          token: 'handoff-token-001',
          fetch_url: 'https://gateway.example.com/context',
          append_event_url: 'https://gateway.example.com/events',
          finish_url: 'https://gateway.example.com/finish',
        },
      })
    },
  })

  assert.deepEqual(handoff, {
    token: 'handoff-token-001',
    fetch_url: 'https://gateway.example.com/context',
    append_event_url: 'https://gateway.example.com/events',
    finish_url: 'https://gateway.example.com/finish',
  })
  assert.deepEqual(requests, [
    {
      url: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
      options: {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          launch_token: 'launch-token-001',
        }),
      },
    },
  ])
})

test('resolveExecutorHandoff keeps direct handoff compatibility', async () => {
  const handoff = await resolveExecutorHandoff({
    urlLike:
      'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?token=handoff-token-001&fetch_url=https%3A%2F%2Fgateway.example.com%2Fcontext&append_event_url=https%3A%2F%2Fgateway.example.com%2Fevents&finish_url=https%3A%2F%2Fgateway.example.com%2Ffinish',
  })

  assert.deepEqual(handoff, {
    token: 'handoff-token-001',
    fetchUrl: 'https://gateway.example.com/context',
    appendEventUrl: 'https://gateway.example.com/events',
    finishUrl: 'https://gateway.example.com/finish',
  })
})

test('resolveExecutorHandoff exchanges manual launch_token when url bootstrap is missing', async () => {
  const requests = []

  const handoff = await resolveExecutorHandoff({
    urlLike: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html',
    bootstrapInput: 'launch-token-004',
    fetchImpl: async (url, options = {}) => {
      requests.push({ url, options })
      return jsonResponse({
        ok: true,
        data: {
          token: 'handoff-token-004',
          fetch_url: 'https://gateway.example.com/context',
          append_event_url: 'https://gateway.example.com/events',
          finish_url: 'https://gateway.example.com/finish',
        },
      })
    },
  })

  assert.deepEqual(handoff, {
    token: 'handoff-token-004',
    fetch_url: 'https://gateway.example.com/context',
    append_event_url: 'https://gateway.example.com/events',
    finish_url: 'https://gateway.example.com/finish',
  })
  assert.deepEqual(requests, [
    {
      url: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
      options: {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          launch_token: 'launch-token-004',
        }),
      },
    },
  ])
})
