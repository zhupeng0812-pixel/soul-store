import type { DesktopEditorTab } from '../types'

export interface EditorTabsState {
  tabs: DesktopEditorTab[]
  activePath: string | null
}

export function createEditorTabsState(initialPaths?: string[]): EditorTabsState
export function ensureEditorTab(
  state: EditorTabsState,
  filePath: string,
  payload?: Partial<DesktopEditorTab>,
): DesktopEditorTab
export function loadEditorTabContent(
  state: EditorTabsState,
  filePath: string,
  payload?: Partial<DesktopEditorTab> & { content?: string; savedContent?: string },
): DesktopEditorTab
export function updateEditorTabDraft(
  state: EditorTabsState,
  filePath: string,
  nextDraft: string,
): DesktopEditorTab
export function markEditorTabSaved(
  state: EditorTabsState,
  filePath: string,
  nextSavedContent: string,
): DesktopEditorTab
export function setActiveEditorTab(state: EditorTabsState, filePath: string): string | null
export function closeEditorTab(state: EditorTabsState, filePath: string): string | null
export function hasDirtyTabs(state: EditorTabsState): boolean
export function serializeEditorTabsState(
  state: EditorTabsState,
): { openTabs: string[]; activeTab: string | null }
