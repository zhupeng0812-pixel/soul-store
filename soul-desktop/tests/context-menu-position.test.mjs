import test from 'node:test'
import assert from 'node:assert/strict'

import { resolveViewportContextMenuPosition } from '../src/desktop/utils/context-menu-position.mjs'

test('context menu keeps default right-down placement when there is enough space', () => {
  const position = resolveViewportContextMenuPosition({
    anchorX: 120,
    anchorY: 80,
    menuWidth: 220,
    menuHeight: 180,
    viewportWidth: 1280,
    viewportHeight: 720,
  })

  assert.deepEqual(position, { left: 120, top: 80 })
})

test('context menu flips left and upward near viewport edges', () => {
  const position = resolveViewportContextMenuPosition({
    anchorX: 1180,
    anchorY: 700,
    menuWidth: 220,
    menuHeight: 180,
    viewportWidth: 1280,
    viewportHeight: 720,
  })

  assert.deepEqual(position, { left: 960, top: 520 })
})

test('context menu clamps inside viewport margins when anchor is too close to the edge', () => {
  const position = resolveViewportContextMenuPosition({
    anchorX: 6,
    anchorY: 4,
    menuWidth: 280,
    menuHeight: 240,
    viewportWidth: 320,
    viewportHeight: 260,
  })

  assert.deepEqual(position, { left: 12, top: 12 })
})
