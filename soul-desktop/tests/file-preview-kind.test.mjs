import test from 'node:test'
import assert from 'node:assert/strict'

import {
  inferStructuredTextKind,
  resolveStructuredTextKind,
} from '../src/desktop/utils/file-preview-kind.mjs'

test('inferStructuredTextKind detects markdown files', () => {
  assert.equal(inferStructuredTextKind('workspace/README.md'), 'markdown')
  assert.equal(inferStructuredTextKind('workspace/guide.MARKDOWN'), 'markdown')
})

test('inferStructuredTextKind detects json and csv-like files', () => {
  assert.equal(inferStructuredTextKind('workspace/config.JSON'), 'json')
  assert.equal(inferStructuredTextKind('workspace/data.csv'), 'csv')
  assert.equal(inferStructuredTextKind('workspace/data.tsv'), 'csv')
})

test('resolveStructuredTextKind prefers structured kinds over generic text', () => {
  assert.equal(resolveStructuredTextKind('text', 'workspace/TOOLS.md'), 'markdown')
  assert.equal(resolveStructuredTextKind('', 'workspace/report.csv'), 'csv')
  assert.equal(resolveStructuredTextKind('json', 'workspace/report.txt'), 'json')
})

test('resolveStructuredTextKind keeps plain text when no structured fallback exists', () => {
  assert.equal(resolveStructuredTextKind('text', 'workspace/notes.txt'), 'text')
  assert.equal(resolveStructuredTextKind('', 'workspace/notes.txt'), 'text')
})
