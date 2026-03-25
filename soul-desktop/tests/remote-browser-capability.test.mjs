import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote chat send injects desktop browser capability payload by default', async () => {
  const cloudSource = await fs.readFile(
    new URL('../electron/cloud-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(cloudSource, /function buildDefaultDesktopChatClientCapabilities\(/)
  assert.match(cloudSource, /client:\s*'soul-desktop'/)
  assert.match(cloudSource, /virtual_skills:\s*\['desktop_browser_open'\]/)
  assert.match(cloudSource, /type:\s*'browser\.open'/)
  assert.match(cloudSource, /mode:\s*'confirm'/)
  assert.match(cloudSource, /client_capabilities:\s*buildDefaultDesktopChatClientCapabilities\(/)
})

test('desktop chat bridge types expose optional client capabilities for remote sends', async () => {
  const apiSource = await fs.readFile(
    new URL('../src/desktop/api/desktop.ts', import.meta.url),
    'utf8',
  )
  const typesSource = await fs.readFile(
    new URL('../src/desktop/types.ts', import.meta.url),
    'utf8',
  )

  assert.match(typesSource, /export interface DesktopChatClientCapabilities \{/)
  assert.match(typesSource, /virtualSkills:\s*string\[\]/)
  assert.match(typesSource, /browser:\s*\{\s*open:/)
  assert.match(typesSource, /clientCapabilities\?: DesktopChatClientCapabilities \| null/)
  assert.match(apiSource, /clientCapabilities\?: DesktopChatClientCapabilities \| null/)
})
