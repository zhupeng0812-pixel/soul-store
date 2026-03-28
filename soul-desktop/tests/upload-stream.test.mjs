import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'

import { createRetriableFileUploadBodyFactory } from '../electron/upload-stream.mjs'

async function readBodyToBuffer(body) {
  const chunks = []
  for await (const chunk of body) {
    chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk))
  }
  return Buffer.concat(chunks)
}

test('createRetriableFileUploadBodyFactory rebuilds a fresh readable body for each retry', async () => {
  const tempDir = await fs.mkdtemp(path.join(os.tmpdir(), 'desktop-upload-stream-test-'))
  const filePath = path.join(tempDir, 'sample.txt')
  const source = Buffer.from('retry-stream-body\n'.repeat(256), 'utf-8')
  await fs.writeFile(filePath, source)

  let seenBytes = 0
  const bodyFactory = createRetriableFileUploadBodyFactory({
    localPath: filePath,
    onChunk: (chunk) => {
      seenBytes += chunk.length
    },
  })

  try {
    const first = bodyFactory()
    const second = bodyFactory()

    assert.notEqual(first.body, second.body)
    assert.deepEqual(await readBodyToBuffer(first.body), source)
    assert.deepEqual(await readBodyToBuffer(second.body), source)
    assert.equal(seenBytes, source.length * 2)
  } finally {
    await fs.rm(tempDir, { recursive: true, force: true })
  }
})

test('createRetriableFileUploadBodyFactory propagates abort to the upload stream', async () => {
  const tempDir = await fs.mkdtemp(path.join(os.tmpdir(), 'desktop-upload-stream-abort-'))
  const filePath = path.join(tempDir, 'sample.txt')
  await fs.writeFile(filePath, Buffer.from('abort-me'.repeat(1024), 'utf-8'))

  const controller = new AbortController()
  const bodyFactory = createRetriableFileUploadBodyFactory({
    localPath: filePath,
    signal: controller.signal,
  })

  try {
    const payload = bodyFactory()
    controller.abort()
    await assert.rejects(readBodyToBuffer(payload.body), /Upload aborted/)
  } finally {
    await fs.rm(tempDir, { recursive: true, force: true })
  }
})
