import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote file tree drag starts from handle and uses root drop target feedback', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const ROOT_DROP_TARGET_KEY = '__workspace_root__'/)
  assert.match(source, /function canStartDrag\(\)/)
  assert.match(source, /function handleHandleDragStart\(event: DragEvent, node: FileTreeNode\)/)
  assert.match(source, /draggable: canStartDrag\(\)/)
  assert.match(source, /onDragstart: \(event: DragEvent\) => \{\s*handleHandleDragStart\(event, node\)/)
  assert.match(source, /dragTargetNodeKey\.value = ROOT_DROP_TARGET_KEY/)
  assert.match(source, /desktop-remote-file-tree-shell--root-drop-target/)
  assert.match(source, /const DRAG_EXPAND_DELAY_MS = 600/)
  assert.match(source, /function scheduleDragExpand\(node: FileTreeNode\)/)
  assert.match(source, /loadChildren\(node\)\.catch/)
  assert.match(source, /function updateDragAutoScroll\(clientY: number\)/)
  assert.match(source, /const DRAG_SCROLL_EDGE_PX = 36/)
  assert.match(source, /const DRAG_SCROLL_STEP_PX = 14/)
  assert.match(source, /window\.setInterval\(\(\) => \{/)
  assert.match(source, /@dragleave="handleTreeBodyDragLeave"/)
  assert.match(source, /\.desktop-remote-file-tree-drag-handle \{/)
})
