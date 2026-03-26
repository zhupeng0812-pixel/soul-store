import test from 'node:test'
import assert from 'node:assert/strict'

import {
  isRemoteTraceCollapsedState,
  toggleRemoteTraceCollapseState,
} from '../src/desktop/utils/remote-trace-collapse.mjs'

test('in-flight runtime traces stay expanded by default', () => {
  assert.equal(
    isRemoteTraceCollapsedState({
      messageId: 'remote-trace:session-a:trace:run-1',
      settledIds: [],
      expandedIds: [],
      collapsedIds: [],
    }),
    false,
  )
})

test('settled runtime traces collapse by default until manually expanded', () => {
  const messageId = 'remote-trace:session-a:trace:run-1'

  assert.equal(
    isRemoteTraceCollapsedState({
      messageId,
      settledIds: [messageId],
      expandedIds: [],
      collapsedIds: [],
    }),
    true,
  )

  const expandedState = toggleRemoteTraceCollapseState({
    messageId,
    settledIds: [messageId],
    expandedIds: [],
    collapsedIds: [],
  })

  assert.deepEqual(expandedState, {
    expandedIds: [messageId],
    collapsedIds: [],
  })
  assert.equal(
    isRemoteTraceCollapsedState({
      messageId,
      settledIds: [messageId],
      expandedIds: expandedState.expandedIds,
      collapsedIds: expandedState.collapsedIds,
    }),
    false,
  )
})

test('users can manually collapse and re-expand an in-flight runtime trace', () => {
  const messageId = 'remote-trace:session-a:trace:run-1'

  const collapsedState = toggleRemoteTraceCollapseState({
    messageId,
    settledIds: [],
    expandedIds: [],
    collapsedIds: [],
  })

  assert.deepEqual(collapsedState, {
    expandedIds: [],
    collapsedIds: [messageId],
  })
  assert.equal(
    isRemoteTraceCollapsedState({
      messageId,
      settledIds: [],
      expandedIds: collapsedState.expandedIds,
      collapsedIds: collapsedState.collapsedIds,
    }),
    true,
  )

  const expandedAgainState = toggleRemoteTraceCollapseState({
    messageId,
    settledIds: [],
    expandedIds: collapsedState.expandedIds,
    collapsedIds: collapsedState.collapsedIds,
  })

  assert.deepEqual(expandedAgainState, {
    expandedIds: [],
    collapsedIds: [],
  })
  assert.equal(
    isRemoteTraceCollapsedState({
      messageId,
      settledIds: [],
      expandedIds: expandedAgainState.expandedIds,
      collapsedIds: expandedAgainState.collapsedIds,
    }),
    false,
  )
})
