import test from 'node:test'
import assert from 'node:assert/strict'

import {
  analyzeMarkdownStructureFromLines,
  collectReferenceDefinitions,
  countQuoteDepth,
  countTableColumns,
  parseMarkdownTableAlignments,
  splitMarkdownTableCells,
  leadingIndentDepth,
  normalizeCodeLanguage,
  parseFenceStart,
  parseCalloutLine,
  resolveMarkdownLinkAtOffset,
  isFenceEnd,
} from '../src/desktop/editor/markdown-live-preview-helpers.mjs'
import {
  buildMarkdownRelativePath,
  resolveMarkdownWorkspacePath,
  stripMarkdownLinkFragment,
} from '../src/desktop/utils/markdown-link-target.mjs'

test('markdown live preview helpers normalize indentation and language as expected', () => {
  assert.equal(leadingIndentDepth('    - item'), 2)
  assert.equal(leadingIndentDepth('\t- item'), 1)
  assert.equal(countQuoteDepth('> > '), 2)
  assert.equal(countTableColumns('| a | b | c |'), 3)
  assert.deepEqual(splitMarkdownTableCells('| a | b | c |'), ['a', 'b', 'c'])
  assert.deepEqual(parseMarkdownTableAlignments('| :--- | :---: | ---: |'), ['left', 'center', 'right'])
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

test('markdown live preview helpers parse callout lines', () => {
  assert.deepEqual(parseCalloutLine('> [!note] Important'), {
    prefix: '> ',
    depth: 1,
    type: 'note',
    title: 'Important',
  })
  assert.deepEqual(parseCalloutLine('>>[!warning]'), {
    prefix: '>>',
    depth: 2,
    type: 'warning',
    title: 'warning',
  })
  assert.equal(parseCalloutLine('> plain quote'), null)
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
    alignments: ['left', 'left'],
  })
  assert.deepEqual(metadata.get(6)?.table, {
    kind: 'separator',
    columns: 2,
    alignments: ['left', 'left'],
  })
  assert.deepEqual(metadata.get(7)?.table, {
    kind: 'body',
    columns: 2,
    alignments: ['left', 'left'],
    bodyIndex: 0,
    lastBody: true,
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

test('markdown live preview helpers resolve inline, reference, autolink, and wikilink targets', () => {
  const referenceDefinitions = collectReferenceDefinitions([
    '[docs]: https://example.com/docs',
  ])

  assert.deepEqual(
    resolveMarkdownLinkAtOffset('[label](https://example.com)', 2, referenceDefinitions),
    { kind: 'inline', target: 'https://example.com', label: 'label' },
  )
  assert.deepEqual(
    resolveMarkdownLinkAtOffset('[docs][docs]', 2, referenceDefinitions),
    { kind: 'reference', target: 'https://example.com/docs', label: 'docs' },
  )
  assert.deepEqual(
    resolveMarkdownLinkAtOffset('<https://example.com>', 5, referenceDefinitions),
    { kind: 'autolink', target: 'https://example.com', label: 'https://example.com' },
  )
  assert.deepEqual(
    resolveMarkdownLinkAtOffset('[[https://example.com|Example]]', 3, referenceDefinitions),
    { kind: 'wikilink', target: 'https://example.com', label: 'Example' },
  )
})

test('markdown workspace link target resolution handles fragments and relative paths', () => {
  assert.equal(stripMarkdownLinkFragment('mainline.md#intro'), 'mainline.md')
  assert.equal(resolveMarkdownWorkspacePath('docs/desktop/README.md', 'mainline.md#intro'), 'docs/desktop/mainline.md')
  assert.equal(resolveMarkdownWorkspacePath('docs/desktop/README.md', './modules/foundation-and-baseline.md'), 'docs/desktop/modules/foundation-and-baseline.md')
  assert.equal(resolveMarkdownWorkspacePath('docs/desktop/README.md', '../summary/desktop-013.md'), 'docs/summary/desktop-013.md')
  assert.equal(resolveMarkdownWorkspacePath('docs/desktop/README.md', 'https://example.com'), null)
  assert.equal(buildMarkdownRelativePath('docs/desktop/README.md', 'docs/desktop/image.png'), 'image.png')
  assert.equal(buildMarkdownRelativePath('docs/desktop/README.md', 'docs/assets/image.png'), '../assets/image.png')
  assert.equal(buildMarkdownRelativePath('README.md', 'images/pasted.png'), 'images/pasted.png')
})

test('markdown live preview structure analysis marks paragraph, list, and quote group boundaries', () => {
  const metadata = analyzeMarkdownStructureFromLines([
    'First paragraph line',
    'Second paragraph line',
    '',
    '- item one',
    '- item two',
    '',
    '> quoted one',
    '> quoted two',
  ])

  assert.deepEqual(metadata.get(1)?.paragraph, { first: true, last: false })
  assert.deepEqual(metadata.get(2)?.paragraph, { first: false, last: true })
  assert.deepEqual(metadata.get(4)?.listBlock, { first: true, last: false })
  assert.deepEqual(metadata.get(5)?.listBlock, { first: false, last: true })
  assert.deepEqual(metadata.get(7)?.quoteBlock, { first: true, last: false })
  assert.deepEqual(metadata.get(8)?.quoteBlock, { first: false, last: true })
})

test('markdown live preview structure analysis groups callout header and body lines', () => {
  const metadata = analyzeMarkdownStructureFromLines([
    '> [!note] Demo',
    '> first line',
    '> second line',
    '',
    '> plain quote',
  ])

  assert.deepEqual(metadata.get(1)?.calloutBlock, {
    first: true,
    last: false,
    header: true,
    type: 'note',
    title: 'Demo',
    depth: 1,
  })
  assert.deepEqual(metadata.get(2)?.calloutBlock, {
    first: false,
    last: false,
    header: false,
    type: 'note',
    title: 'Demo',
    depth: 1,
  })
  assert.deepEqual(metadata.get(3)?.calloutBlock, {
    first: false,
    last: true,
    header: false,
    type: 'note',
    title: 'Demo',
    depth: 1,
  })
  assert.equal(metadata.get(2)?.quoteBlock, undefined)
  assert.deepEqual(metadata.get(5)?.quoteBlock, { first: true, last: true })
})
