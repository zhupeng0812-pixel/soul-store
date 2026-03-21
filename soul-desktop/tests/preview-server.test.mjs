import test from 'node:test'
import assert from 'node:assert/strict'
import { createRemoteHtmlPreviewManager } from '../electron/preview-server.mjs'

test('remote html preview server serves entry html, relative assets, and root-relative assets', async () => {
  const requestedPaths = []
  const files = new Map([
    ['site/index.html', { body: '<!doctype html><html><head><link rel="stylesheet" href="/assets/site.css"></head><body><script type="module" src="./app.js"></script></body></html>', contentType: 'text/plain; charset=utf-8' }],
    ['site/app.js', { body: 'console.log("preview-ok")', contentType: 'text/plain; charset=utf-8' }],
    ['assets/site.css', { body: 'body { color: rgb(12, 34, 56); }', contentType: 'text/plain; charset=utf-8' }],
  ])

  const manager = createRemoteHtmlPreviewManager({
    resolveRemoteFile: async (_instanceId, relativePath) => {
      requestedPaths.push(relativePath)
      const match = files.get(relativePath)
      if (!match) {
        throw new Error('远程资源不存在或当前账号不可见')
      }
      return {
        buffer: Buffer.from(match.body),
        contentType: match.contentType,
      }
    },
  })

  const preview = await manager.createPreview('instance-1', 'site/index.html')
  try {
    const htmlResponse = await fetch(preview.url)
    assert.equal(htmlResponse.status, 200)
    assert.match(htmlResponse.headers.get('content-type') || '', /text\/html/)
    assert.match(await htmlResponse.text(), /site\.css/)

    const relativeAssetResponse = await fetch(new URL('./app.js', preview.url))
    assert.equal(relativeAssetResponse.status, 200)
    assert.match(relativeAssetResponse.headers.get('content-type') || '', /javascript/)
    assert.equal(await relativeAssetResponse.text(), 'console.log("preview-ok")')

    const rootAssetResponse = await fetch(new URL('/assets/site.css', preview.url))
    assert.equal(rootAssetResponse.status, 200)
    assert.match(rootAssetResponse.headers.get('content-type') || '', /text\/css/)
    assert.match(await rootAssetResponse.text(), /rgb\(12, 34, 56\)/)

    assert.deepEqual(requestedPaths, [
      'site/index.html',
      'site/app.js',
      'assets/site.css',
    ])
  } finally {
    await manager.disposePreview(preview.previewId)
  }
})

test('remote html preview server returns 404 for missing assets', async () => {
  const manager = createRemoteHtmlPreviewManager({
    resolveRemoteFile: async (_instanceId, relativePath) => {
      if (relativePath === 'site/index.html') {
        return {
          buffer: Buffer.from('<!doctype html><html><body>ok</body></html>'),
          contentType: 'text/html; charset=utf-8',
        }
      }
      throw new Error('远程资源不存在或当前账号不可见')
    },
  })

  const preview = await manager.createPreview('instance-2', 'site/index.html')
  try {
    const origin = new URL(preview.url).origin
    const response = await fetch(`${origin}/site/missing.js`)
    assert.equal(response.status, 404)
    assert.match(await response.text(), /Preview asset not found/)
  } finally {
    await manager.disposePreview(preview.previewId)
  }
})
