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
  assert.match(
    source,
    /<\/div>\s*\n\s*<div class="desktop-global-upload-host shrink-0">\s*\n\s*<DesktopInlineUploadBar[\s\S]*?@cancel="uploadDisplay\.cancelCurrent\(\)"[\s\S]*?\/>\s*\n\s*<\/div>\s*\n\s*<div class="desktop-shell-body flex min-h-0 flex-1 overflow-hidden">/,
  )
  assert.match(
    source,
    /<DesktopInlineUploadBar\s*\n\s*class="desktop-global-upload-ribbon"\s*\n\s*:visible="Boolean\(currentUploadDisplay\?\.visible\)"\s*\n\s*:progress="currentUploadDisplay\?\.progress \?\? 0"\s*\n\s*:finalizing="Boolean\(currentUploadDisplay\?\.finalizing\)"\s*\n\s*:disabled="Boolean\(currentUploadDisplay\?\.disabled\)"\s*\n\s*@cancel="uploadDisplay\.cancelCurrent\(\)"\s*\/>/,
  )
})

test('desktop inline upload bar uses full-width ribbon styling with hover-only cancel affordance', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopInlineUploadBar.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /class="desktop-inline-upload-bar"/)
  assert.match(source, /\.desktop-inline-upload-bar\s*\{[\s\S]*?\bwidth:\s*100%;/)
  assert.match(source, /\.desktop-inline-upload-bar\s*\{[\s\S]*?\bborder-radius:\s*0;/)
  assert.match(source, /\.desktop-inline-upload-bar\s*\{[\s\S]*?\bpadding:\s*0 10px 0 14px;/)
  assert.match(source, /\.desktop-inline-upload-bar__track\s*\{[\s\S]*?\bheight:\s*4px;/)
  assert.match(source, /\.desktop-inline-upload-bar\s*\{[\s\S]*?\bmin-height:\s*28px;/)
  assert.match(source, /\.desktop-inline-upload-bar__cancel\s*\{[\s\S]*?\bopacity:\s*0;/)
  assert.match(source, /\.desktop-inline-upload-bar__cancel\s*\{[\s\S]*?\bpointer-events:\s*none;/)
  assert.match(
    source,
    /\.desktop-inline-upload-bar:hover \.desktop-inline-upload-bar__cancel,\s*\n\.desktop-inline-upload-bar:focus-within \.desktop-inline-upload-bar__cancel \{[\s\S]*?\bopacity:\s*1;[\s\S]*?\bpointer-events:\s*auto;/,
  )
  assert.doesNotMatch(source, /\n\.desktop-inline-upload-bar__cancel:disabled\s*\{[\s\S]*?\bopacity:\s*0\.4;/)
  assert.match(
    source,
    /\.desktop-inline-upload-bar:hover \.desktop-inline-upload-bar__cancel:disabled,\s*\n\.desktop-inline-upload-bar:focus-within \.desktop-inline-upload-bar__cancel:disabled\s*\{[\s\S]*?\bopacity:\s*0\.4;/,
  )
})
