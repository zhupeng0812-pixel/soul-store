import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workspace tree exposes blank, workspace, and session context menus', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const contextMenuVisible = ref\(false\)/)
  assert.match(source, /function openBlankContextMenu\(event: MouseEvent\)/)
  assert.match(source, /function openWorkspaceContextMenu\(event: MouseEvent, workspace: DesktopWorkspace\)/)
  assert.match(source, /function openSessionContextMenu\([\s\S]*session: TreeSessionEntry,\s*\)/)
  assert.match(source, /async function handleContextMenuAction\(action: string\)/)
  assert.match(source, /window\.addEventListener\('pointerdown', handleWindowPointerDown, true\)/)
  assert.match(source, /window\.addEventListener\('keydown', handleWindowKeydown\)/)
  assert.match(source, /@contextmenu="openBlankContextMenu\(\$event\)"/)
  assert.match(source, /@contextmenu\.prevent="openWorkspaceContextMenu\(\$event, workspace\)"/)
  assert.match(source, /@contextmenu\.prevent="openSessionContextMenu\(\$event, workspace, session\)"/)
  assert.match(source, /workspace-tree-context-menu/)
  assert.match(source, /刷新工作区树/)
  assert.match(source, /显示更多工作区/)
  assert.match(source, /打开工作区/)
  assert.match(source, /新建任务/)
  assert.match(source, /刷新会话/)
  assert.match(source, /重命名/)
  assert.match(source, /置顶工作区/)
  assert.match(source, /移除工作区/)
  assert.match(source, /打开任务/)
  assert.match(source, /删除任务/)
  assert.match(source, /case 'refresh-workspace':[\s\S]*await refreshWorkspaceSessions\(target\.workspace\)/)
  assert.match(source, /case 'pin-workspace':[\s\S]*await toggleWorkspaceFavorite\(target\.workspace\)/)
  assert.match(source, /case 'open-session':[\s\S]*await requestSessionOpen\(target\.workspace, target\.session\)/)
})
