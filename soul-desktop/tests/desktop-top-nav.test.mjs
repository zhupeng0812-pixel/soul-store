import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('workspace nav click is ignored while already inside a workspace route', async () => {
  const source = await fs.readFile(new URL('../src/desktop/components/DesktopTopNav.vue', import.meta.url), 'utf8')

  assert.match(source, /const inWorkspaceRoute = computed\(\(\) => routeName\.value\.startsWith\('DesktopWorkspace'\)\)/)
  assert.match(source, /if \(item\.key === 'workspaces' && inWorkspaceRoute\.value\) \{\s*return\s*\}/)
  assert.match(source, /@click="handleNavClick\(item\)"/)
})
