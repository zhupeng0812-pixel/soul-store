import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant heartbeat filter includes the latest english heartbeat leakage markers', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const INTERNAL_HEARTBEAT_PROCESS_MARKERS = \[/)
  assert.match(source, /const INTERNAL_HEARTBEAT_RESPONSE_MARKERS = \[/)
  assert.match(source, /const INTERNAL_HEARTBEAT_PARTIAL_MARKERS = \[/)
  assert.match(source, /i'll read the heartbeat\.md file/)
  assert.match(source, /essentially empty/)
  assert.match(source, /skip heartbeat api calls/)
  assert.match(source, /no actual tasks listed that need attention/)
  assert.match(source, /function isInternalHeartbeatLeakText\(value: unknown\)/)
  assert.match(source, /function isPotentialInternalHeartbeatLeakText\(value: unknown\)/)
})
