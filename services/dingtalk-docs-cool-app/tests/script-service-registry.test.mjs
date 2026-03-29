import test from 'node:test'
import assert from 'node:assert/strict'

import { registerOpenClawScriptFunctions } from '../src/lib/script-service-registry.mjs'

test('script service registry wires cool-app functions through the handoff client', async () => {
  const registered = new Map()
  const events = []
  const dingdocsScript = {
    workbook: {
      getActiveSheet() {
        return {
          getName() {
            return 'Sheet1'
          },
        }
      },
      getSheets() {
        return [
          {
            getName() {
              return 'Sheet1'
            },
          },
        ]
      },
    },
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

  assert.equal(typeof registered.get('openclawFetchExecutionContext'), 'function')
  assert.equal(typeof registered.get('openclawAppendExecutionEvent'), 'function')
  assert.equal(typeof registered.get('openclawFinishExecution'), 'function')
  assert.equal(typeof registered.get('openclawPing'), 'function')
  assert.equal(typeof registered.get('openclawInspectWorkbookRuntime'), 'function')
  assert.equal(typeof registered.get('openclawPrepareExecution'), 'function')
  assert.equal(typeof registered.get('openclawRunWorkbookExecution'), 'function')

  const ping = await registered.get('openclawPing')()

  assert.deepEqual(ping, {
    ok: true,
    name: 'openclawPing',
    diagnostics: {
      workbook_available: true,
      workbook_methods: ['getActiveSheet', 'getSheets'],
      active_sheet: 'Sheet1',
      available_sheets: ['Sheet1'],
    },
  })

  const inspected = await registered.get('openclawInspectWorkbookRuntime')()

  assert.equal(inspected.ok, true)
  assert.deepEqual(inspected.diagnostics, {
    workbook_available: true,
    workbook_methods: ['getActiveSheet', 'getSheets'],
    active_sheet: 'Sheet1',
    available_sheets: ['Sheet1'],
  })

  const prepared = await registered.get('openclawPrepareExecution')({
    handoff: {
      token: 'handoff-token-001',
      fetchUrl: 'https://gateway.example.com/context',
      appendEventUrl: 'https://gateway.example.com/events',
      finishUrl: 'https://gateway.example.com/finish',
    },
  })

  assert.equal(prepared.ok, true)
  assert.equal(prepared.context.data.execution.execution_id, 'docexec-001')
  assert.deepEqual(prepared.diagnostics, {
    workbook_available: true,
    workbook_methods: ['getActiveSheet', 'getSheets'],
    active_sheet: 'Sheet1',
    available_sheets: ['Sheet1'],
  })
  assert.deepEqual(events[0], {
    event_type: 'executor_ready',
    level: 'info',
    message: 'OpenClaw cool app executor is ready',
    details: prepared.diagnostics,
  })
})
