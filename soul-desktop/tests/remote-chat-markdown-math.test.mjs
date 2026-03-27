import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant chat markdown renderer reuses shared markdown preview pipeline', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import \{ renderMarkdownPreview \} from '\.\.\/utils\/markdown-preview\.ts'/)
  assert.match(source, /return renderMarkdownPreview\(content \|\| '', \{ enableCodeCopyButtons: true \}\)\.html/)
  assert.doesNotMatch(source, /allowHtml:\s*true/)
  assert.doesNotMatch(source, /marked\.parse\(/)
})
