import test from 'node:test'
import assert from 'node:assert/strict'

import { createHandoffClient } from '../src/lib/handoff-client.mjs'

function jsonResponse(payload) {
  return {
    async json() {
      return payload
    },
  }
}

test('handoff client fetches execution context with bearer token', async () => {
  const requests = []
  const client = createHandoffClient({
    handoff: {
      token: 'handoff-token-001',
      fetchUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/executor/executions/docexec-001',
      appendEventUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/executor/executions/docexec-001/events',
      finishUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/executor/executions/docexec-001/finish',
    },
    fetchImpl: async (url, options = {}) => {
      requests.push({ url, options })
      return jsonResponse({ ok: true, data: { execution: { execution_id: 'docexec-001' } } })
    },
  })

  const payload = await client.fetchExecutionContext()

  assert.equal(payload.data.execution.execution_id, 'docexec-001')
  assert.deepEqual(requests[0], {
    url: 'https://gateway.example.com/api/v1/dingtalk/docs/executor/executions/docexec-001',
    options: {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        Authorization: 'Bearer handoff-token-001',
      },
    },
  })
})

test('handoff client posts execution event and finish payloads as json', async () => {
  const requests = []
  const client = createHandoffClient({
    handoff: {
      token: 'handoff-token-001',
      fetchUrl: 'https://gateway.example.com/context',
      appendEventUrl: 'https://gateway.example.com/events',
      finishUrl: 'https://gateway.example.com/finish',
    },
    fetchImpl: async (url, options = {}) => {
      requests.push({ url, options })
      return jsonResponse({ ok: true, data: { status: 'ok' } })
    },
  })

  await client.appendExecutionEvent({
    event_type: 'executor_ready',
    message: 'cool app executor loaded',
  })
  await client.finishExecution({
    status: 'failed',
    error_message: 'not implemented',
  })

  assert.equal(requests[0].url, 'https://gateway.example.com/events')
  assert.equal(requests[0].options.method, 'POST')
  assert.equal(requests[0].options.headers.Authorization, 'Bearer handoff-token-001')
  assert.equal(requests[0].options.headers['Content-Type'], 'application/json')
  assert.deepEqual(JSON.parse(requests[0].options.body), {
    event_type: 'executor_ready',
    message: 'cool app executor loaded',
  })

  assert.equal(requests[1].url, 'https://gateway.example.com/finish')
  assert.equal(requests[1].options.method, 'POST')
  assert.deepEqual(JSON.parse(requests[1].options.body), {
    status: 'failed',
    error_message: 'not implemented',
  })
})

test('handoff client posts workbook run requests as json', async () => {
  const requests = []
  const client = createHandoffClient({
    handoff: {
      token: 'handoff-token-002',
      fetchUrl: 'https://gateway.example.com/context',
      appendEventUrl: 'https://gateway.example.com/events',
      finishUrl: 'https://gateway.example.com/finish',
      runUrl: 'https://gateway.example.com/run-workbook-openapi',
    },
    fetchImpl: async (url, options = {}) => {
      requests.push({ url, options })
      return jsonResponse({ ok: true, data: { status: 'applied' } })
    },
  })

  await client.runWorkbookExecution()

  assert.deepEqual(requests, [
    {
      url: 'https://gateway.example.com/run-workbook-openapi',
      options: {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          Authorization: 'Bearer handoff-token-002',
        },
      },
    },
  ])
})
