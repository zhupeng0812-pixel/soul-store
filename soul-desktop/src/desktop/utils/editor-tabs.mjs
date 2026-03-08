function nowIso() {
  return new Date().toISOString()
}

function createTab(filePath, payload = {}) {
  return {
    filePath,
    title: payload.title || filePath.split('/').pop() || filePath,
    kind: payload.kind || 'text',
    draft: payload.draft || '',
    savedContent: payload.savedContent || '',
    dirty: Boolean(payload.dirty),
    absolutePath: payload.absolutePath || null,
    updatedAt: payload.updatedAt || nowIso(),
  }
}

export function createEditorTabsState(initialPaths = []) {
  const uniquePaths = Array.from(new Set((initialPaths || []).filter(Boolean)))
  const tabs = uniquePaths.map((filePath) => createTab(filePath))
  return {
    tabs,
    activePath: tabs[0]?.filePath || null,
  }
}

export function ensureEditorTab(state, filePath, payload = {}) {
  const existing = state.tabs.find((tab) => tab.filePath === filePath)
  if (existing) {
    Object.assign(existing, payload, { updatedAt: nowIso() })
    state.activePath = filePath
    return existing
  }
  const next = createTab(filePath, payload)
  state.tabs = [...state.tabs, next]
  state.activePath = filePath
  return next
}

export function loadEditorTabContent(state, filePath, payload = {}) {
  const tab = ensureEditorTab(state, filePath, payload)
  const nextContent = payload.content ?? payload.savedContent ?? ''
  tab.kind = payload.kind || tab.kind
  tab.title = payload.title || tab.title
  tab.savedContent = nextContent
  tab.absolutePath = payload.absolutePath || tab.absolutePath
  if (!tab.dirty) {
    tab.draft = nextContent
  }
  tab.updatedAt = nowIso()
  return tab
}

export function updateEditorTabDraft(state, filePath, nextDraft) {
  const tab = ensureEditorTab(state, filePath)
  tab.draft = nextDraft
  tab.dirty = nextDraft !== tab.savedContent
  tab.updatedAt = nowIso()
  return tab
}

export function markEditorTabSaved(state, filePath, nextSavedContent) {
  const tab = ensureEditorTab(state, filePath)
  tab.savedContent = nextSavedContent
  tab.draft = nextSavedContent
  tab.dirty = false
  tab.updatedAt = nowIso()
  return tab
}

export function setActiveEditorTab(state, filePath) {
  if (!state.tabs.some((tab) => tab.filePath === filePath)) {
    return state.activePath
  }
  state.activePath = filePath
  return state.activePath
}

export function closeEditorTab(state, filePath) {
  const currentIndex = state.tabs.findIndex((tab) => tab.filePath === filePath)
  if (currentIndex < 0) {
    return state.activePath
  }
  state.tabs = state.tabs.filter((tab) => tab.filePath !== filePath)
  if (state.activePath === filePath) {
    const fallback = state.tabs[currentIndex] || state.tabs[currentIndex - 1] || null
    state.activePath = fallback?.filePath || null
  }
  return state.activePath
}

export function hasDirtyTabs(state) {
  return state.tabs.some((tab) => tab.dirty)
}

export function serializeEditorTabsState(state) {
  return {
    openTabs: state.tabs.map((tab) => tab.filePath),
    activeTab: state.activePath || null,
  }
}
