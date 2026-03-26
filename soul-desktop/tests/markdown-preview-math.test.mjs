import test from 'node:test'
import assert from 'node:assert/strict'

import { renderMarkdownPreview } from '../src/desktop/utils/markdown-preview.ts'

test('markdown preview renders inline and display math with katex markup', () => {
  const source = [
    '金刚石导热系数：$k \\\\approx 2000 \\\\sim 2200\\\\ \\text{W/(m\\\\cdot K)}$',
    '',
    '$$A=\\\\frac{Q \\\\cdot dX}{k \\\\cdot \\\\Delta T}$$',
  ].join('\n')

  const result = renderMarkdownPreview(source)

  assert.match(result.html, /class="katex"/)
  assert.match(result.html, /class="katex-display"/)
  assert.doesNotMatch(result.html, /<p>\$k/)
  assert.doesNotMatch(result.html, /\$\$A=/)
})

test('markdown preview falls back to literal text when math formula is invalid', () => {
  const source = '$$A=\\\\frac{Q \\\\cdot dX}{k \\\\cdot \\\\Delta T$$'
  const result = renderMarkdownPreview(source)

  assert.match(result.html, /desktop-markdown-math-fallback/)
  assert.match(result.html, /\$\$A=\\\\frac\{Q \\\\cdot dX\}\{k \\\\cdot \\\\Delta T\$\$|\$\$A=\\\\frac\{Q \\\\cdot dX\}\/\{k \\\\cdot \\\\Delta T\$\$/)
})
