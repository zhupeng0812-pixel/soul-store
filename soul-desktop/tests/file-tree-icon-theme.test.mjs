import test from 'node:test'
import assert from 'node:assert/strict'

import { resolveFileTreeIcon } from '../src/desktop/utils/file-tree-icon-theme.ts'

test('resolveFileTreeIcon prefers Seti exact filename rules over generic extensions', () => {
  const icon = resolveFileTreeIcon({
    name: 'vite.config.ts',
    path: 'workspace/vite.config.ts',
    previewKind: 'text',
    isDir: false,
  })

  assert.equal(icon.kind, 'font')
  assert.equal(icon.glyph.codePointAt(0), 0xe09c)
  assert.equal(icon.color, '#cbcb41')
})

test('resolveFileTreeIcon matches compound extensions and preview fallbacks', () => {
  const specIcon = resolveFileTreeIcon({
    name: 'app.spec.ts',
    path: 'workspace/app.spec.ts',
    previewKind: 'text',
    isDir: false,
  })

  assert.equal(specIcon.kind, 'font')
  assert.equal(specIcon.glyph.codePointAt(0), 0xe099)
  assert.equal(specIcon.color, '#e37933')

  const markdownIcon = resolveFileTreeIcon({
    name: 'notes',
    path: 'workspace/notes',
    previewKind: 'markdown',
    isDir: false,
  })

  assert.equal(markdownIcon.kind, 'font')
  assert.equal(markdownIcon.glyph.codePointAt(0), 0xe060)
  assert.equal(markdownIcon.color, '#519aba')
})

test('resolveFileTreeIcon returns the Seti folder glyph for directories', () => {
  const icon = resolveFileTreeIcon({
    name: 'src',
    path: 'workspace/src',
    previewKind: '',
    isDir: true,
  })

  assert.equal(icon.kind, 'svg')
  assert.match(icon.svg, /<svg\b/)
  assert.match(icon.svg, /viewBox="0 0 32 32"/)
})
