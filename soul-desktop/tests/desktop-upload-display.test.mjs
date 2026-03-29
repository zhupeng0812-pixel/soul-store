import test from 'node:test'
import assert from 'node:assert/strict'
import { createDesktopUploadDisplayRegistry } from '../src/desktop/layout/upload-display.mjs'

test('registry selects the newest visible upload source', () => {
  const registry = createDesktopUploadDisplayRegistry()
  const firstCancel = () => {}
  const secondCancel = () => {}

  registry.upsert('source-a', {
    sourceId: 'source-a',
    visible: true,
    progress: 0.25,
    finalizing: false,
    startedAt: 10,
    cancel: firstCancel,
  })
  registry.upsert('source-b', {
    sourceId: 'source-b',
    visible: true,
    progress: 0.5,
    finalizing: false,
    startedAt: 20,
    cancel: secondCancel,
  })

  assert.equal(registry.current.value?.sourceId, 'source-b')
})

test('registry falls back to the next newest visible source when the latest disappears', () => {
  const registry = createDesktopUploadDisplayRegistry()

  registry.upsert('source-a', {
    sourceId: 'source-a',
    visible: true,
    progress: 0.25,
    finalizing: false,
    startedAt: 10,
    cancel() {},
  })
  registry.upsert('source-b', {
    sourceId: 'source-b',
    visible: true,
    progress: 0.5,
    finalizing: false,
    startedAt: 20,
    cancel() {},
  })
  registry.remove('source-b')

  assert.equal(registry.current.value?.sourceId, 'source-a')
})

test('registry forwards cancel to the currently displayed source', () => {
  const registry = createDesktopUploadDisplayRegistry()
  let cancelCount = 0

  registry.upsert('source-a', {
    sourceId: 'source-a',
    visible: true,
    progress: 0.25,
    finalizing: false,
    startedAt: 10,
    cancel() {
      cancelCount += 1
    },
  })

  registry.cancelCurrent()

  assert.equal(cancelCount, 1)
})
