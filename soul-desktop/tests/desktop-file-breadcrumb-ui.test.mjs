import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('breadcrumb navigator renders directory segments as buttons and files as terminal labels', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileBreadcrumbNavigator.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /defineProps<\{/)
  assert.match(source, /segments: .*\[\]/)
  assert.match(source, /segment\.kind === 'dir'/)
  assert.match(source, /NCascader/)
  assert.match(source, /@update:value="\(value, option\) => \{ void handleSelect\(value, option\) \}"/)
  assert.match(source, /pendingSaveFailures/)
})
