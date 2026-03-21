import test from 'node:test'
import assert from 'node:assert/strict'

import {
  formatTextLanguageLabel,
  guessPreviewKindFromPath,
  inferTextLanguageId,
  isTextLikePreviewKind,
} from '../shared/file-language.mjs'

test('guessPreviewKindFromPath keeps programming files in text preview while preserving media kinds', () => {
  assert.equal(guessPreviewKindFromPath('workspace/app.js'), 'text')
  assert.equal(guessPreviewKindFromPath('workspace/service.py'), 'text')
  assert.equal(guessPreviewKindFromPath('workspace/index.html'), 'text')
  assert.equal(guessPreviewKindFromPath('workspace/readme.md'), 'markdown')
  assert.equal(guessPreviewKindFromPath('workspace/table.csv'), 'csv')
  assert.equal(guessPreviewKindFromPath('workspace/diagram.png'), 'image')
  assert.equal(guessPreviewKindFromPath('workspace/archive.zip'), 'binary')
})

test('inferTextLanguageId resolves common programming languages and special filenames', () => {
  assert.equal(inferTextLanguageId('workspace/app.js', 'text'), 'javascript')
  assert.equal(inferTextLanguageId('workspace/component.tsx', 'text'), 'tsx')
  assert.equal(inferTextLanguageId('workspace/task.py', 'text'), 'python')
  assert.equal(inferTextLanguageId('workspace/index.html', 'text'), 'html')
  assert.equal(inferTextLanguageId('workspace/config.yaml', 'text'), 'yaml')
  assert.equal(inferTextLanguageId('workspace/App.vue', 'text'), 'vue')
  assert.equal(inferTextLanguageId('workspace/.env', 'text'), 'ini')
  assert.equal(inferTextLanguageId('workspace/Dockerfile', 'text'), 'shell')
  assert.equal(inferTextLanguageId('workspace/notes.txt', 'text'), 'text')
})

test('text language helpers expose stable text-like and badge labels', () => {
  assert.equal(isTextLikePreviewKind('text'), true)
  assert.equal(isTextLikePreviewKind('markdown'), true)
  assert.equal(isTextLikePreviewKind('image'), false)
  assert.equal(formatTextLanguageLabel('python', 'text'), 'Python')
  assert.equal(formatTextLanguageLabel('', 'json'), 'JSON')
  assert.equal(formatTextLanguageLabel('', 'text'), 'Text')
})
