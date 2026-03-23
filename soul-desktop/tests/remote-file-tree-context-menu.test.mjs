import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote file tree repositions context menus after measuring rendered size', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import \{ resolveViewportContextMenuPosition \} from '\.\.\/utils\/context-menu-position\.mjs'/)
  assert.match(source, /function getContextMenuActionShortcut\(action: string\)/)
  assert.match(source, /function isContextMenuActionDisabled\(action: string\)/)
  assert.match(source, /async function positionContextMenu\(anchorX: number, anchorY: number\)/)
  assert.match(source, /await nextTick\(\)/)
  assert.match(source, /contextMenuRef\.value\?\.getBoundingClientRect\(\)/)
  assert.match(source, /resolveViewportContextMenuPosition\(\{\s*anchorX,\s*anchorY,\s*menuWidth: menuRect\.width,\s*menuHeight: menuRect\.height,/)
  assert.match(source, /window\.addEventListener\('resize', handleWindowResize\)/)
  assert.match(source, /function handleWindowResize\(\) \{\s*if \(!contextMenuVisible\.value\) return\s*void positionContextMenu\(contextMenuAnchorX\.value, contextMenuAnchorY\.value\)\s*\}/)
  assert.match(source, /max-width: min\(360px, calc\(100vw - 24px\)\);/)
  assert.match(source, /max-height: calc\(100vh - 24px\);/)
  assert.match(source, /overflow-y: auto;/)
  assert.match(source, /overflow-wrap: anywhere;/)
  assert.match(source, /Ctrl\+Alt\+N/)
  assert.match(source, /Ctrl\+Alt\+Shift\+N/)
  assert.match(source, /F2/)
  assert.match(source, /Delete/)
  assert.match(source, /:disabled="isContextMenuActionDisabled\('rename'\)"/)
  assert.match(source, /:disabled="isContextMenuActionDisabled\('delete'\)"/)
  assert.match(source, /contextMenuNode\.isDir \? '引用文件夹到对话' : '引用到对话'/)
  assert.match(source, /void showContextMenu\(event\.clientX, event\.clientY, null\)/)
  assert.match(source, /await showContextMenu\(event\.clientX, event\.clientY, node\)/)
})
