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
  assert.match(source, /const renameVisible = ref\(false\)/)
  assert.match(source, /const renameTargetNode = ref<FileTreeNode \| null>\(null\)/)
  assert.match(source, /const renameDialogTitle = computed\(\(\) =>\s*renameTargetNode\.value\?\.isDir \? '重命名目录' : '重命名文件',?\s*\)/)
  assert.match(source, /function openRenameModal\(node: FileTreeNode\)/)
  assert.match(source, /startRenameSelected\(\) \{\s*const node = getCurrentNode\(\)\s*if \(!node\) return\s*openRenameModal\(node\)\s*\}/)
  assert.match(source, /onDblclick: \(event: MouseEvent\) => \{\s*event\.preventDefault\(\)\s*event\.stopPropagation\(\)\s*openRenameModal\(node\)\s*\}/)
  assert.match(source, /:disabled="isContextMenuActionDisabled\('rename'\)"/)
  assert.match(source, /:disabled="isContextMenuActionDisabled\('delete'\)"/)
  assert.match(source, /contextMenuNode\.isDir \? '引用文件夹到对话' : '引用到对话'/)
  assert.match(source, /void showContextMenu\(event\.clientX, event\.clientY, null\)/)
  assert.match(source, /await showContextMenu\(event\.clientX, event\.clientY, node\)/)
  assert.match(source, /<NModal[\s\S]*v-model:show="renameVisible"[\s\S]*:title="renameDialogTitle"/)
  assert.match(source, /@update:show="\(\s*show\s*\) => \{ if \(!show\) resetRenameDialogState\(\) \}"/)
  assert.doesNotMatch(source, /const isRenaming = renamingKey\.value === node\.key/)
  assert.doesNotMatch(source, /h\(NInput, \{/)
})
