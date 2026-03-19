import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop code editor uses CodeMirror 6 packages', async () => {
  const packageSource = await fs.readFile(
    new URL('../package.json', import.meta.url),
    'utf8',
  )
  const componentSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopCodeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(packageSource, /"@codemirror\/lang-markdown"/)
  assert.match(packageSource, /"@codemirror\/view"/)
  assert.match(packageSource, /"@codemirror\/state"/)
  assert.match(packageSource, /"@codemirror\/commands"/)
  assert.doesNotMatch(packageSource, /"codemirror-editor-vue3"/)
  assert.doesNotMatch(packageSource, /"@types\/codemirror"/)
  assert.match(componentSource, /from '@codemirror\/state'/)
  assert.match(componentSource, /from '@codemirror\/view'/)
  assert.match(componentSource, /from '@codemirror\/commands'/)
  assert.doesNotMatch(componentSource, /codemirror-editor-vue3/)
  assert.doesNotMatch(componentSource, /from 'codemirror'/)
  assert.doesNotMatch(componentSource, /\bbasicSetup\b/)
  assert.doesNotMatch(componentSource, /import type \{ Editor \} from 'codemirror'/)
})

test('markdown preview sync uses the shared editor controller instead of CM5 editor APIs', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/utils/markdown-preview-sync.ts', import.meta.url),
    'utf8',
  )

  assert.match(source, /DesktopCodeEditorController/)
  assert.match(source, /editor\.getSourceLine\(\)/)
  assert.match(source, /editorRef\.value\.scrollBy\(event\.deltaY\)/)
  assert.doesNotMatch(source, /getScrollInfo\(/)
  assert.doesNotMatch(source, /lineAtHeight\(/)
  assert.doesNotMatch(source, /heightAtLine\(/)
  assert.doesNotMatch(source, /from 'codemirror'/)
})
