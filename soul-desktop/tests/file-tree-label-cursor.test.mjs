import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop file tree labels use default cursor instead of text cursor', async () => {
  const localTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileTree.vue', import.meta.url),
    'utf8',
  )
  const remoteTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(localTreeSource, /class:\s*'block flex-1 truncate cursor-default select-none'/)
  assert.match(remoteTreeSource, /class:\s*'block flex-1 truncate cursor-default select-none'/)
  assert.doesNotMatch(remoteTreeSource, /cursor-text/)
})
