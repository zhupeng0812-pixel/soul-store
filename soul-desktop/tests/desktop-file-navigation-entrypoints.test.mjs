import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

function extractFunctionBody(source, name) {
  const declaration = new RegExp(`\\b(?:async\\s+)?function\\s+${name}\\s*\\(`)
  const match = declaration.exec(source)
  assert.ok(match, `expected to find function ${name}`)

  const bodyStart = source.indexOf('{', match.index)
  assert.notEqual(bodyStart, -1, `expected ${name} to have a function body`)

  let depth = 0
  for (let index = bodyStart; index < source.length; index += 1) {
    const char = source[index]
    if (char === '{') depth += 1
    if (char === '}') depth -= 1
    if (depth === 0) {
      return source.slice(bodyStart + 1, index)
    }
  }

  assert.fail(`expected to extract body for function ${name}`)
}

test('files view routes file selection entrypoints through context.fileNavigation', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )

  const handleSelectedBody = extractFunctionBody(source, 'handleSelected')
  assert.match(handleSelectedBody, /context\.fileNavigation\.openEntry\(entry\)/)
  assert.doesNotMatch(handleSelectedBody, /previewPaneRef\.value\?\.save\?\.\(\{ silent: true \}\)/)
  assert.doesNotMatch(handleSelectedBody, /context\.updateSelectedEntry\(/)

  const openRelativePathFromPreviewBody = extractFunctionBody(source, 'openRelativePathFromPreview')
  assert.match(openRelativePathFromPreviewBody, /context\.fileNavigation\.openRelativePath\(relativePath\)/)
  assert.doesNotMatch(openRelativePathFromPreviewBody, /previewPaneRef\.value\?\.save\?\.\(\{ silent: true \}\)/)
  assert.doesNotMatch(openRelativePathFromPreviewBody, /context\.updateSelectedEntry\(/)
  assert.doesNotMatch(openRelativePathFromPreviewBody, /const nextEntry: DesktopFileEntry =/)
})

test('workbench view routes selection and collaborate-open entrypoints through context.fileNavigation', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  const handleSelectedBody = extractFunctionBody(source, 'handleSelected')
  assert.match(handleSelectedBody, /context\.fileNavigation\.openEntry\(entry\)/)
  assert.doesNotMatch(handleSelectedBody, /previewPaneRef\.value\?\.save\?\.\(\{ silent: true \}\)/)
  assert.doesNotMatch(handleSelectedBody, /context\.updateSelectedEntry\(/)

  const openFileFromCollaborateBody = extractFunctionBody(source, 'openFileFromCollaborate')
  assert.match(openFileFromCollaborateBody, /context\.fileNavigation\.openRelativePath\(relativePath\)/)
  assert.doesNotMatch(openFileFromCollaborateBody, /previewPaneRef\.value\?\.save\?\.\(\{ silent: true \}\)/)
  assert.doesNotMatch(openFileFromCollaborateBody, /context\.persistWorkspaceState\(/)
  assert.doesNotMatch(openFileFromCollaborateBody, /context\.updateSelectedEntry\(/)
  assert.match(openFileFromCollaborateBody, /navigateToMode\('split'\)/)
})

test('collaborate view routes open-file requests through context.fileNavigation before navigating to files', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceCollaborateView.vue', import.meta.url),
    'utf8',
  )

  const openFileFromCollaborateBody = extractFunctionBody(source, 'openFileFromCollaborate')
  assert.match(openFileFromCollaborateBody, /context\.fileNavigation\.openRelativePath\(relativePath\)/)
  assert.doesNotMatch(openFileFromCollaborateBody, /previewPaneRef\.value\?\.save\?\.\(\{ silent: true \}\)/)
  assert.doesNotMatch(openFileFromCollaborateBody, /context\.persistWorkspaceState\(/)
  assert.doesNotMatch(openFileFromCollaborateBody, /context\.updateSelectedEntry\(/)
  assert.match(openFileFromCollaborateBody, /router\.push\(/)
})
