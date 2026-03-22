import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote preview pane supports inline rename from the header title', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /\(e: 'renamed', entry: DesktopFileEntry\): void/)
  assert.match(source, /const renamingFileName = ref\(false\)/)
  assert.match(source, /function startRenameFileName\(\)/)
  assert.match(source, /await desktopApi\.cloud\.renameFile\(props\.instanceId, currentPath, nextRelativePath\)/)
  assert.match(source, /const saved = await saveFile\(\{ silent: true \}\)/)
  assert.match(source, /emit\('renamed', \{/)
  assert.match(source, /@dblclick\.stop\.prevent="startRenameFileName"/)
  assert.match(source, /v-if="renamingFileName && canRenameCurrentEntry"/)
  assert.match(source, /@blur="void commitRenameFileName\(\{ fromBlur: true \}\)"/)
})

test('workspace file views sync selected path after remote preview rename', async () => {
  const filesView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(filesView, /function handleRemotePreviewRenamed\(entry: DesktopFileEntry\)/)
  assert.match(filesView, /context\.updateSelectedEntry\(entry\)/)
  assert.match(filesView, /context\.persistWorkspaceState\(\{\s*activeTab: nextActiveTab,\s*openTabs: nextOpenTabs,\s*\}\)/)
  assert.match(filesView, /@renamed="handleRemotePreviewRenamed"/)

  assert.match(workbenchView, /function handleRemotePreviewRenamed\(entry: DesktopFileEntry\)/)
  assert.match(workbenchView, /context\.updateSelectedEntry\(entry\)/)
  assert.match(workbenchView, /context\.persistWorkspaceState\(\{\s*activeTab: nextActiveTab,\s*openTabs: nextOpenTabs,\s*\}\)/)
  assert.match(workbenchView, /@renamed="handleRemotePreviewRenamed"/)
})
