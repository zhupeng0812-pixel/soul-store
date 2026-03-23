import { inject, type ComputedRef, type InjectionKey, type Ref } from 'vue'

import type {
  DesktopFileEntry,
  DesktopSettings,
  DesktopRemoteWorkspaceSummary,
  DesktopWorkspace,
  DesktopWorkspaceViewState,
} from '../types'

export interface DesktopWorkspaceContextValue {
  workspace: Ref<DesktopWorkspace | null>
  workspaceState: Ref<DesktopWorkspaceViewState | null>
  settings: Ref<DesktopSettings | null>
  selectedEntry: Ref<DesktopFileEntry | null>
  selectedPath: Ref<string | null>
  activeExpandedPaths: ComputedRef<string[]>
  isRemoteWorkspace: ComputedRef<boolean>
  remoteWorkspaceSummary: Ref<DesktopRemoteWorkspaceSummary | null>
  remoteBridgeOffline: ComputedRef<boolean>
  remoteFatalError: Ref<string | null>
  remoteWarning: Ref<string | null>
  loading: Ref<boolean>
  refreshingRemote: Ref<boolean>
  restartingRemoteWorkspace: Ref<boolean>
  deletingRemoteWorkspace: Ref<boolean>
  reloadWorkspace: () => Promise<void>
  refreshRemoteWorkspace: () => Promise<void>
  applyRemoteSummary: (summary: DesktopRemoteWorkspaceSummary | null) => void
  persistWorkspaceState: (patch: Partial<DesktopWorkspaceViewState>) => void
  persistWorkspaceLayout: (patch: Partial<DesktopSettings['workspace']>) => void
  updateSelectedEntry: (entry: DesktopFileEntry | null) => void
  updateSelectedFile: (filePath: string | null) => void
  updateExpandedKeys: (keys: string[]) => void
  updatePreviewState: (patch: Partial<DesktopWorkspaceViewState>) => void
  setLastSessionId: (sessionId: string | null) => void
}

export const DesktopWorkspaceContextKey: InjectionKey<DesktopWorkspaceContextValue> = Symbol(
  'DesktopWorkspaceContext',
)

export function useDesktopWorkspaceContext() {
  const context = inject(DesktopWorkspaceContextKey, null)
  if (!context) {
    throw new Error('DesktopWorkspaceContext is not available')
  }
  return context
}
