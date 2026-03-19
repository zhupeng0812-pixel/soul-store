import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote assistant composer uses a textarea with bounded autosize', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(
    source,
    /<NInput[\s\S]*?v-model:value="composer"[\s\S]*?type="textarea"[\s\S]*?:autosize="\{ minRows: 1, maxRows: 6 \}"/,
  )
})
