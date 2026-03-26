import test from 'node:test'
import assert from 'node:assert/strict'

import { registerOpenClawScriptFunctions } from '../src/lib/script-service-registry.mjs'

test('script service registry wires cool-app functions through the handoff client', async () => {
  const registered = new Map()
  const events = []
  const dingdocsScript = {
    workbook: {},
    registerScript(name, handler) {
      registered.set(name, handler)
    },
  }
  const fakeClient = {
    async fetchExecutionContext() {
      return {
        ok: true,
        data: {
          session: { edit_session_id: 'docedit-001' },
          execution: { execution_id: 'docexec-001' },
        },
      }
    },
    async appendExecutionEvent(payload) {
      events.push(payload)
      return { ok: true, data: { sequence_no: events.length } }
    },
    async finishExecution(payload) {
      return { ok: true, data: payload }
    },
  }

  registerOpenClawScriptFunctions({
    dingdocsScript,
    clientFactory: () => fakeClient,
  })

  assert.equal(typeof registered.get('openclaw.fetchExecutionContext'), 'function')
  assert.equal(typeof registered.get('openclaw.appendExecutionEvent'), 'function')
  assert.equal(typeof registered.get('openclaw.finishExecution'), 'function')
  assert.equal(typeof registered.get('openclaw.prepareExecution'), 'function')
  assert.equal(typeof registered.get('openclaw.runWorkbookExecution'), 'function')

  const prepared = await registered.get('openclaw.prepareExecution')({
    handoff: {
      token: 'handoff-token-001',
      fetchUrl: 'https://gateway.example.com/context',
      appendEventUrl: 'https://gateway.example.com/events',
      finishUrl: 'https://gateway.example.com/finish',
    },
  })

  assert.equal(prepared.ok, true)
  assert.equal(prepared.context.data.execution.execution_id, 'docexec-001')
  assert.equal(prepared.workbookAvailable, true)
  assert.deepEqual(events[0], {
    event_type: 'executor_ready',
    level: 'info',
    message: 'OpenClaw cool app executor is ready',
    details: {
      workbook_available: true,
    },
  })
})
