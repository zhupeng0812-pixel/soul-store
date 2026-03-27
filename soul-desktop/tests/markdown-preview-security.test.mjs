import test from 'node:test'
import assert from 'node:assert/strict'

import { renderMarkdownPreview } from '../src/desktop/utils/markdown-preview.ts'

test('markdown preview escapes raw inline HTML by default', () => {
  const payload = '<img src=x onerror=alert(1)><script>alert(1)</script>'
  const result = renderMarkdownPreview(payload)

  assert.doesNotMatch(result.html, /<img\b/i)
  assert.doesNotMatch(result.html, /<script\b/i)
  assert.match(result.html, /&lt;img src=x onerror=alert\(1\)&gt;/)
  assert.match(result.html, /&lt;script&gt;alert\(1\)&lt;\/script&gt;/)
})

test('markdown preview can still opt into trusted raw HTML rendering', () => {
  const trusted = '<sup>2</sup>'
  const result = renderMarkdownPreview(trusted, { allowHtml: true })

  assert.match(result.html, /<sup>2<\/sup>/)
})
