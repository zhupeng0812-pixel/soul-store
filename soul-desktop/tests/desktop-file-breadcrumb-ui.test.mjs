import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('breadcrumb navigator renders directory segments as buttons and files as terminal labels', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopFileBreadcrumbNavigator.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /defineProps<\{/)
  assert.match(source, /segments:\s*[^]*?\[\]/)
  assert.match(source, /popoverRootPath:\s*string\s*\|\s*null/)
  assert.match(source, /popoverStatus:\s*'idle'\s*\|\s*'loading'\s*\|\s*'cached'\s*\|\s*'fresh'\s*\|\s*'error'/)
  assert.match(source, /popoverOptions:\s*Record<string,\s*unknown>\[\]/)
  assert.match(source, /segment\.kind === 'dir'/)
  assert.match(source, /defineEmits<\{/)
  assert.match(source, /open-directory/)
  assert.match(source, /select-file/)
  assert.match(source, /NCascader/)
  assert.match(source, /@update:value="\(value, option\) => \{ void handleSelect\(value, option\) \}"/)
  assert.match(source, /if \(path == null\) return/)
  assert.doesNotMatch(source, /if \(!path\) return/)
  assert.match(source, /pendingSaveFailures/)
})
