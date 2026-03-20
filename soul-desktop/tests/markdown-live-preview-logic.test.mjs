import test from 'node:test'
import assert from 'node:assert/strict'

import {
  analyzeMarkdownStructureFromLines,
  countQuoteDepth,
  countTableColumns,
  leadingIndentDepth,
  normalizeCodeLanguage,
  parseFenceStart,
  isFenceEnd,
} from '../src/desktop/editor/markdown-live-preview-helpers.mjs'

test('markdown live preview helpers normalize indentation and language as expected', () => {
  assert.equal(leadingIndentDepth('    - item'), 2)
  assert.equal(leadingIndentDepth('\t- item'), 1)
  assert.equal(countQuoteDepth('> > '), 2)
  assert.equal(countTableColumns('| a | b | c |'), 3)
  assert.equal(normalizeCodeLanguage('TS'), 'javascript')
  assert.equal(normalizeCodeLanguage('python'), 'python')
})

test('markdown live preview helpers parse fence boundaries', () => {
  assert.deepEqual(parseFenceStart('```ts'), {
    marker: '`',
    length: 3,
    language: 'ts',
  })
  assert.equal(isFenceEnd('```', '`', 3), true)
  assert.equal(isFenceEnd('``', '`', 3), false)
})

test('markdown live preview structure analysis detects code blocks, tables, rules, and references', () => {
  const metadata = analyzeMarkdownStructureFromLines([
    '```ts',
    'const total = items.reduce((sum, item) => sum + item.price, 0)',
    '```',
    '',
    '| name | value |',
    '| --- | --- |',
    '| total | 10 |',
    '',
    '---',
    '',
    '[docs]: https://example.com',
  ])

  assert.deepEqual(metadata.get(1)?.codeBlock, {
    kind: 'fence-start',
    language: 'ts',
  })
  assert.deepEqual(metadata.get(2)?.codeBlock, {
    kind: 'body',
    language: 'ts',
    firstBody: true,
    lastBody: true,
  })
  assert.deepEqual(metadata.get(3)?.codeBlock, {
    kind: 'fence-end',
    language: 'ts',
  })
  assert.deepEqual(metadata.get(5)?.table, {
    kind: 'header',
    columns: 2,
  })
  assert.deepEqual(metadata.get(6)?.table, {
    kind: 'separator',
    columns: 2,
  })
  assert.deepEqual(metadata.get(7)?.table, {
    kind: 'body',
    columns: 2,
  })
  assert.equal(metadata.get(9)?.horizontalRule, true)
  assert.deepEqual(metadata.get(11)?.referenceDefinition, {
    label: 'docs',
  })
})

test('markdown live preview structure analysis detects setext headings without turning underline into hr', () => {
  const metadata = analyzeMarkdownStructureFromLines([
    'Section heading',
    '---',
    '',
    'Main heading',
    '===',
  ])

  assert.deepEqual(metadata.get(1)?.setextHeading, { level: 2 })
  assert.equal(metadata.get(2)?.setextUnderline, true)
  assert.equal(metadata.get(2)?.horizontalRule, undefined)
  assert.deepEqual(metadata.get(4)?.setextHeading, { level: 1 })
  assert.equal(metadata.get(5)?.setextUnderline, true)
})

test('markdown live preview structure analysis detects leading frontmatter block', () => {
  const metadata = analyzeMarkdownStructureFromLines([
    '---',
    'title: Demo',
    'tags: [one, two]',
    '---',
    '',
    '# Heading',
  ])

  assert.deepEqual(metadata.get(1)?.frontmatter, { kind: 'start', format: 'yaml' })
  assert.deepEqual(metadata.get(2)?.frontmatter, { kind: 'body', format: 'yaml' })
  assert.deepEqual(metadata.get(3)?.frontmatter, { kind: 'body', format: 'yaml' })
  assert.deepEqual(metadata.get(4)?.frontmatter, { kind: 'end', format: 'yaml' })
  assert.equal(metadata.get(4)?.horizontalRule, undefined)
})
