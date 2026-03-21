import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

import { createObjectUrlFromDataUrl, revokeObjectUrl } from '../src/desktop/utils/blob-url.mjs'

test('pdf preview helper converts data urls into object urls', () => {
  const dataUrl = 'data:application/pdf;base64,SGVsbG8='
  const objectUrl = createObjectUrlFromDataUrl(dataUrl)
  assert.equal(typeof objectUrl, 'string')
  assert.match(objectUrl || '', /^blob:/)
  revokeObjectUrl(objectUrl)
})

test('pdf preview panes and attachment preview use blob urls instead of raw data urls', async () => {
  const localPreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopPreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remotePreviewSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemotePreviewPane.vue', import.meta.url),
    'utf8',
  )
  const remoteAssistantSource = await fs.readFile(
    new URL('../src/desktop/components/DesktopRemoteAssistantPanel.vue', import.meta.url),
    'utf8',
  )

  assert.match(localPreviewSource, /createObjectUrlFromDataUrl/)
  assert.match(localPreviewSource, /const pdfPreviewUrl = ref<string \| null>\(null\)/)
  assert.match(localPreviewSource, /<iframe :src="pdfPreviewUrl" class="desktop-pdf-frame"/)
  assert.doesNotMatch(localPreviewSource, /<iframe :src="current\.dataUrl" class="desktop-pdf-frame"/)

  assert.match(remotePreviewSource, /createObjectUrlFromDataUrl/)
  assert.match(remotePreviewSource, /const pdfPreviewUrl = ref<string \| null>\(null\)/)
  assert.match(remotePreviewSource, /<iframe :src="pdfPreviewUrl" class="desktop-pdf-frame"/)
  assert.doesNotMatch(remotePreviewSource, /<iframe :src="current\.dataUrl" class="desktop-pdf-frame"/)

  assert.match(remoteAssistantSource, /createObjectUrlFromDataUrl/)
  assert.match(remoteAssistantSource, /const attachmentPdfPreviewUrl = ref<string \| null>\(null\)/)
  assert.match(remoteAssistantSource, /v-else-if="attachmentPreview\.kind === 'pdf' && attachmentPdfPreviewUrl"/)
  assert.match(remoteAssistantSource, /:src="attachmentPdfPreviewUrl"/)
})
