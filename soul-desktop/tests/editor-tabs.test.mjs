import test from 'node:test'
import assert from 'node:assert/strict'

import {
  closeEditorTab,
  createEditorTabsState,
  ensureEditorTab,
  loadEditorTabContent,
  markEditorTabSaved,
  serializeEditorTabsState,
  setActiveEditorTab,
  updateEditorTabDraft,
} from '../src/desktop/utils/editor-tabs.mjs'

test('editor tab state opens tabs and tracks active tab', () => {
  const state = createEditorTabsState(['materials/brief.md'])
  assert.equal(state.activePath, 'materials/brief.md')
  assert.equal(state.tabs.length, 1)

  ensureEditorTab(state, 'outputs/result.md', { title: 'result.md' })
  assert.equal(state.activePath, 'outputs/result.md')
  assert.equal(state.tabs.length, 2)

  setActiveEditorTab(state, 'materials/brief.md')
  assert.equal(state.activePath, 'materials/brief.md')
})

test('editor tab state tracks dirty changes and save transitions', () => {
  const state = createEditorTabsState()
  loadEditorTabContent(state, 'materials/brief.md', {
    title: 'brief.md',
    kind: 'markdown',
    content: '# Brief\n',
  })

  updateEditorTabDraft(state, 'materials/brief.md', '# Brief\n\nUpdated\n')
  assert.equal(state.tabs[0].dirty, true)
  assert.equal(state.tabs[0].draft, '# Brief\n\nUpdated\n')

  markEditorTabSaved(state, 'materials/brief.md', '# Brief\n\nUpdated\n')
  assert.equal(state.tabs[0].dirty, false)
  assert.equal(state.tabs[0].savedContent, '# Brief\n\nUpdated\n')
})

test('editor tab state closes tabs and serializes recovery payload', () => {
  const state = createEditorTabsState()
  ensureEditorTab(state, 'materials/brief.md', { title: 'brief.md' })
  ensureEditorTab(state, 'outputs/result.md', { title: 'result.md' })

  closeEditorTab(state, 'outputs/result.md')
  assert.equal(state.tabs.length, 1)

  const serialized = serializeEditorTabsState(state)
  assert.deepEqual(serialized, {
    openTabs: ['materials/brief.md'],
    activeTab: 'materials/brief.md',
  })
})
