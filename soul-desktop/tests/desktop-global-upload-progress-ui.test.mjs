import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop layout mounts a global upload ribbon host below the titlebar', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopLayout.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import DesktopInlineUploadBar from '\.\/DesktopInlineUploadBar\.vue'/)
  assert.match(source, /import \{\s*createDesktopUploadDisplayRegistry,\s*DesktopUploadDisplayContextKey,\s*\} from '\.\.\/layout\/upload-display\.mjs'/)
  assert.match(source, /const uploadDisplay = createDesktopUploadDisplayRegistry\(\)/)
  assert.match(source, /provide\(DesktopUploadDisplayContextKey,\s*uploadDisplay\)/)
  assert.match(source, /const currentUploadDisplay = computed\(\(\) => uploadDisplay\.current\.value\)/)
  assert.match(source, /class="desktop-global-upload-host shrink-0"/)
  assert.match(source, /<DesktopInlineUploadBar\s+class="desktop-global-upload-ribbon"[\s\S]*:visible="Boolean\(currentUploadDisplay\?\.visible\)"[\s\S]*:progress="currentUploadDisplay\?\.progress \?\? 0"[\s\S]*:finalizing="Boolean\(currentUploadDisplay\?\.finalizing\)"[\s\S]*:disabled="Boolean\(currentUploadDisplay\?\.disabled\)"[\s\S]*@cancel="uploadDisplay\.cancelCurrent\(\)"/)
})

test('desktop inline upload bar uses full-width ribbon styling with hover-only cancel affordance', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopInlineUploadBar.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /class="desktop-inline-upload-bar"/)
  assert.match(source, /width: 100%;/)
  assert.match(source, /border-radius: 0;/)
  assert.match(source, /padding: 0 10px 0 14px;/)
  assert.match(source, /height: 4px;/)
  assert.match(source, /height: 28px;/)
  assert.match(source, /opacity: 0;/)
  assert.match(source, /pointer-events: none;/)
  assert.match(source, /\.desktop-inline-upload-bar:hover \.desktop-inline-upload-bar__cancel,/)
  assert.match(source, /\.desktop-inline-upload-bar:focus-within \.desktop-inline-upload-bar__cancel \{/)
  assert.match(source, /opacity: 1;/)
  assert.match(source, /pointer-events: auto;/)
})
