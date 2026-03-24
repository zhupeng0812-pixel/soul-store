import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote workspace tree loads 20 workspaces at a time and exposes a load-more footer', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteWorkspaceTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const REMOTE_WORKSPACE_PAGE_SIZE = 20/)
  assert.match(source, /const targetCount = Math\.max\(options\.targetCount \|\| REMOTE_WORKSPACE_PAGE_SIZE, REMOTE_WORKSPACE_PAGE_SIZE\)/)
  assert.match(source, /desktopApi\.cloud\.listRemoteWorkspacesPage\(\s*\{\s*limit:\s*Math\.min\(REMOTE_WORKSPACE_PAGE_SIZE, targetCount - offset\),\s*offset,/)
  assert.match(source, /desktopApi\.cloud\.listRemoteWorkspacesPage\(\s*\{\s*limit:\s*REMOTE_WORKSPACE_PAGE_SIZE,\s*offset:\s*loadedRemoteWorkspaceCount\.value,/)
  assert.match(source, /const canLoadMoreWorkspaces = computed\(/)
  assert.match(source, /v-if="canLoadMoreWorkspaces"/)
  assert.match(source, /@click="loadMoreWorkspaces"/)
  assert.match(source, /'显示更多'/)
  assert.match(source, /\.desktop-tree-load-more \{[\s\S]*background: color-mix\(in srgb, var\(--desktop-panel-muted-bg\) 84%, var\(--desktop-border-strong\) 16%\);/)
  assert.match(source, /\.desktop-tree-load-more:hover \{[\s\S]*background: color-mix\(in srgb, var\(--desktop-panel-muted-bg\) 62%, var\(--desktop-highlight\) 38%\);/)
  assert.doesNotMatch(source, /\.desktop-tree-load-more \{[\s\S]*white 42%/)
  assert.match(source, /targetCount:\s*Math\.max\(loadedRemoteWorkspaceCount\.value, REMOTE_WORKSPACE_PAGE_SIZE\)/)
})
