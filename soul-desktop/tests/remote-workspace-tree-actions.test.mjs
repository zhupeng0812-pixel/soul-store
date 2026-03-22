import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workspace tree exposes pin action before delete and sorts favorites first', async () => {
  const treeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceTree.vue', import.meta.url),
    'utf8',
  )
  const iconNamesSource = await fs.readFile(
    new URL('../src/desktop/components/desktop-icon-names.ts', import.meta.url),
    'utf8',
  )
  const iconSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopIcon.vue', import.meta.url),
    'utf8',
  )

  assert.match(treeSource, /if \(left\.favorite !== right\.favorite\) \{\s*return left\.favorite \? -1 : 1\s*\}/)
  assert.match(treeSource, /async function toggleWorkspaceFavorite\(workspace: DesktopWorkspace\)/)
  assert.match(treeSource, /favorite: !workspace\.favorite/)
  assert.match(treeSource, /updatedWorkspace\.favorite \? '工作区已置顶' : '已取消置顶'/)
  assert.match(treeSource, /aria-label="新建任务"/)
  assert.match(treeSource, /:aria-label="workspace\.favorite \? '取消置顶工作区' : '置顶工作区'"/)
  assert.match(treeSource, /DesktopIcon name="plus" :size="12"[\s\S]*DesktopIcon name="pin" :size="12"[\s\S]*DesktopIcon name="trash" :size="12"/)
  assert.doesNotMatch(treeSource, /DesktopIcon name="plus" :size="16"/)
  assert.match(treeSource, /\.desktop-tree-workspace__actions \{[\s\S]*gap:\s*2px;/)
  assert.match(treeSource, /\.desktop-tree-workspace__meta \{[\s\S]*width:\s*78px;[\s\S]*min-width:\s*78px;/)
  assert.match(iconNamesSource, /\| 'pin'/)
  assert.match(iconSource, /pin:\s*markRaw\(Pin\)/)
})
