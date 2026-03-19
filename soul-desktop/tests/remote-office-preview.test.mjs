import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('remote preview pane mounts ONLYOFFICE inline editor for office documents', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /import DesktopRemoteOfficeEditor from '\.\/DesktopRemoteOfficeEditor\.vue'/)
  assert.match(source, /\/\\\.\(doc\|docx\|xls\|xlsx\|csv\)\$\/i/)
  assert.match(source, /<DesktopRemoteOfficeEditor[\s\S]*:instance-id="instanceId"/)
  assert.match(source, /<NButton[\s\S]*v-if="isOfficeDocumentSelected"[\s\S]*>[\s\S]*桌面版[\s\S]*<\/NButton>/)
})

test('remote office editor loads config before falling back to desktop app', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteOfficeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /desktopApi\.cloud\.getRemoteOfficeConfig\(/)
  assert.match(source, /new docsApi\.DocEditor\(editorHostId, createEditorConfig\(loadToken\)\)/)
  assert.match(source, /ONLYOFFICE 在线编辑/)
  assert.match(source, /用桌面版打开/)
})

test('remote office editor renders host before marking online', async () => {
  const source = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteOfficeEditor.vue', import.meta.url),
    'utf8',
  )

  assert.match(source, /const editorSurfaceVisible = ref\(false\)/)
  assert.match(source, /editorSurfaceVisible\.value = true[\s\S]*await nextTick\(\)[\s\S]*await mountEditor/)
  assert.match(source, /v-if="editorSurfaceVisible"/)
  assert.match(source, /onDocumentReady:/)
  assert.match(source, /editorReady\.value = true/)
})

test('electron main imports remote office config handler directly', async () => {
  const mainSource = await fs.readFile(
    new URL('../electron/main.mjs', import.meta.url),
    'utf8',
  )

  assert.match(mainSource, /getRemoteOfficeConfig,/)
  assert.doesNotMatch(mainSource, /cloudManagerModule\.getRemoteOfficeConfig/)
})

test('workspace file views no longer auto-launch desktop ONLYOFFICE on selection', async () => {
  const filesView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceFilesView.vue', import.meta.url),
    'utf8',
  )
  const workbenchView = await fs.readFile(
    new URL('../src/desktop/views/DesktopWorkspaceWorkbenchView.vue', import.meta.url),
    'utf8',
  )

  assert.match(filesView, /async function handleSelected\(entry:[\s\S]*context\.updateSelectedEntry\(entry\)[\s\S]*\}/)
  assert.doesNotMatch(filesView, /const session = await desktopApi\.cloud\.openOfficeDocument\(/)
  assert.match(workbenchView, /async function handleSelected\(entry:[\s\S]*context\.updateSelectedEntry\(entry\)[\s\S]*\}/)
  assert.doesNotMatch(workbenchView, /const session = await desktopApi\.cloud\.openOfficeDocument\(/)
})

test('desktop office sync manager supports spreadsheets and csv', async () => {
  const source = await fs.readFile(
    new URL('../electron/office-sync-manager.mjs', import.meta.url),
    'utf8',
  )

  assert.match(source, /const OFFICE_DOCUMENT_PATTERN = \/\\\.\(doc\|docx\|xls\|xlsx\|csv\)\$\/i/)
})
