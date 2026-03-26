import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop file trees render Seti icons at 16px', async () => {
  const localTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileTree.vue', import.meta.url),
    'utf8',
  )
  const remoteTreeSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteFileTree.vue', import.meta.url),
    'utf8',
  )

  assert.match(localTreeSource, /h\(DesktopSetiFileIcon,[\s\S]*size:\s*16,/)
  assert.match(remoteTreeSource, /h\(DesktopSetiFileIcon,[\s\S]*size:\s*16,/)
})
