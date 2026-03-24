import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote preview pane isolates stale load responses and save snapshots by path', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /let fileLoadRequestId = 0/)
  assert.match(source, /const requestId = \+\+fileLoadRequestId/)
  assert.match(source, /const targetPath = String\(props\.entry\?\.relativePath \|\| ''\)/)
  assert.match(source, /if \(requestId !== fileLoadRequestId \|\| String\(props\.entry\?\.relativePath \|\| ''\) !== targetPath\) \{\s*return\s*\}/)
  assert.match(source, /const contentToSave = draft\.value/)
  assert.match(source, /await desktopApi\.cloud\.writeFile\(props\.instanceId, targetPath, contentToSave\)/)
  assert.match(source, /if \(String\(props\.entry\?\.relativePath \|\| ''\) === targetPath\) \{/)
})

test('local preview pane isolates stale load responses and save snapshots by active path', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /let fileLoadRequestId = 0/)
  assert.match(source, /const requestId = \+\+fileLoadRequestId/)
  assert.match(source, /if \(requestId !== fileLoadRequestId\) \{\s*return\s*\}/)
  assert.match(source, /if \(\(props\.entry\?\.relativePath \|\| editorState\.activePath \|\| ''\) === relativePath\) \{/)
  assert.match(source, /const targetPath = activeTab\.value\.filePath/)
  assert.match(source, /const contentToSave = activeTab\.value\.draft/)
  assert.match(source, /await props\.adapter\.write\(targetPath, contentToSave\)/)
  assert.match(source, /if \(\(props\.entry\?\.relativePath \|\| editorState\.activePath \|\| ''\) === targetPath\) \{/)
})
