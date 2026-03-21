import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote preview pane requests html preview sessions and renders iframe preview mode', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const htmlPreviewMode = ref<'rendered' \| 'source'>\('rendered'\)/)
  assert.match(source, /desktopApi\.cloud\.createRemoteHtmlPreview\(props\.instanceId, props\.entry\.relativePath\)/)
  assert.match(source, /desktopApi\.cloud\.disposeRemoteHtmlPreview\(previewId\)/)
  assert.match(source, /desktopApi\.app\.openExternal\(htmlPreviewFrameSrc\.value\)/)
  assert.match(source, /htmlPreviewMode === 'rendered'/)
  assert.match(source, /sandbox="allow-same-origin allow-scripts allow-forms allow-popups allow-modals"/)
  assert.match(source, /<iframe[\s\S]*class="desktop-html-preview-frame"/)
})

test('desktop bridge wires remote html preview methods through main and preload', async () => {
  const mainSource = await fs.readFile(
    new URL('../electron/main.mjs', import.meta.url),
    'utf8',
  )
  const preloadSource = await fs.readFile(
    new URL('../electron/preload.mjs', import.meta.url),
    'utf8',
  )
  const apiSource = await fs.readFile(
    new URL('../src/desktop/api/desktop.ts', import.meta.url),
    'utf8',
  )
  const typesSource = await fs.readFile(
    new URL('../src/desktop/types.ts', import.meta.url),
    'utf8',
  )

  assert.match(mainSource, /ipcMain\.handle\('desktop:cloud:create-html-preview', \(_event, instanceId, relativePath\) =>/)
  assert.match(mainSource, /ipcMain\.handle\('desktop:cloud:dispose-html-preview', \(_event, previewId\) =>/)
  assert.match(mainSource, /disposeRemoteHtmlPreviewSessions\(\)\.catch\(\(\) => \{\}\)/)
  assert.match(preloadSource, /createRemoteHtmlPreview: \(instanceId, relativePath\) => ipcRenderer\.invoke\('desktop:cloud:create-html-preview', instanceId, relativePath\)/)
  assert.match(preloadSource, /disposeRemoteHtmlPreview: \(previewId\) => ipcRenderer\.invoke\('desktop:cloud:dispose-html-preview', previewId\)/)
  assert.match(apiSource, /createRemoteHtmlPreview: \(instanceId: string, relativePath: string\) =>/)
  assert.match(apiSource, /disposeRemoteHtmlPreview: \(previewId: string\) =>/)
  assert.match(typesSource, /export interface DesktopRemoteHtmlPreviewSession/)
  assert.match(typesSource, /createRemoteHtmlPreview\(instanceId: string, relativePath: string\): Promise<DesktopRemoteHtmlPreviewSession>/)
})
