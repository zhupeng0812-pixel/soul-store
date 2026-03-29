import test from 'node:test'
import assert from 'node:assert/strict'
import { createDesktopUploadDisplayRegistry } from '../src/desktop/layout/upload-display.mjs'

test('registry selects the newest visible upload source', () => {
  const registry = createDesktopUploadDisplayRegistry()
  const firstCancel = () => {}
  const secondCancel = () => {}

  registry.upsert('source-a', {
    visible: true,
    progress: 0.25,
    finalizing: false,
    startedAt: 10,
    cancel: firstCancel,
  })
  registry.upsert('source-b', {
    visible: true,
    progress: 0.5,
    finalizing: false,
    startedAt: 20,
    cancel: secondCancel,
  })

  assert.equal(registry.current.value?.sourceId, 'source-b')
  assert.equal(registry.current.value?.progress, 0.5)
})

test('registry falls back to the next newest visible source when the latest disappears', () => {
  const registry = createDesktopUploadDisplayRegistry()

  registry.upsert('source-a', {
    visible: true,
    progress: 0.25,
    finalizing: false,
    startedAt: 10,
    cancel() {},
  })
  registry.upsert('source-b', {
    visible: true,
    progress: 0.5,
    finalizing: false,
    startedAt: 20,
    cancel() {},
  })
  registry.remove('source-b')

  assert.equal(registry.current.value?.sourceId, 'source-a')
})

test('registry keeps the later-started source selected when startedAt timestamps tie', () => {
  const registry = createDesktopUploadDisplayRegistry()

  registry.upsert('source-a', {
    visible: true,
    progress: 0.25,
    finalizing: false,
    startedAt: 10,
    cancel() {},
  })
  registry.upsert('source-b', {
    visible: true,
    progress: 0.5,
    finalizing: false,
    startedAt: 10,
    cancel() {},
  })

  assert.equal(registry.current.value?.sourceId, 'source-b')

  registry.upsert('source-a', {
    visible: true,
    progress: 0.6,
    finalizing: false,
    startedAt: 10,
    cancel() {},
  })

  assert.equal(registry.current.value?.sourceId, 'source-b')
})

test('registry forwards cancel to the currently displayed source', () => {
  const registry = createDesktopUploadDisplayRegistry()
  let canceled = false

  registry.upsert('source-a', {
    visible: true,
    progress: 0.25,
    finalizing: false,
    startedAt: 10,
    async cancel() {
      await Promise.resolve()
      canceled = true
    },
  })

  return registry.cancelCurrent().then(() => {
    assert.equal(canceled, true)
  })
})
