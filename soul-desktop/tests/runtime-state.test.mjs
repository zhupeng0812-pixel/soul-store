import test from 'node:test'
import assert from 'node:assert/strict'

import { deriveRunState } from '../src/desktop/utils/runtime-state.mjs'

function makeRun(overrides = {}) {
  return {
    runId: 'run-1',
    state: 'running',
    ...overrides,
  }
}

function makeEvent(type, payload = {}, overrides = {}) {
  return {
    eventId: `${type}-${Math.random()}`,
    runId: 'run-1',
    payload,
    type,
    ...overrides,
  }
}

test('deriveRunState prefers terminal completion events over stale running state', () => {
  const run = makeRun({ state: 'running' })
  const events = [
    makeEvent('run.state_changed', { state: 'running' }),
    makeEvent('message.delta', { delta: 'hello' }),
    makeEvent('run.state_changed', { state: 'completed' }),
    makeEvent('run.completed'),
  ]

  assert.equal(deriveRunState(run, events), 'completed')
})

test('deriveRunState returns tool_pending while waiting for approval', () => {
  const run = makeRun({ state: 'running' })
  const events = [
    makeEvent('run.state_changed', { state: 'running' }),
    makeEvent('tool.proposed', { toolCallId: 'tool-1' }),
  ]

  assert.equal(deriveRunState(run, events), 'tool_pending')
})

test('deriveRunState falls back to run state when no events exist', () => {
  const run = makeRun({ state: 'completed' })

  assert.equal(deriveRunState(run, []), 'completed')
  assert.equal(deriveRunState(run, null), 'completed')
})
