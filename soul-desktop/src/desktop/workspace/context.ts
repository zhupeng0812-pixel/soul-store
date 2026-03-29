import { inject, type ComputedRef, type InjectionKey, type Ref } from 'vue'

import type {
  DesktopFileEntry,
  DesktopSettings,
  DesktopRemoteWorkspaceSummary,
  DesktopWorkspace,
  DesktopWorkspaceViewState,
} from '../types'

export interface DesktopFileNavigationSaveFailure {
  message: string
  draftSnapshot: string
}

export type DesktopFileNavigationBreadcrumbPopoverStatus =
  | 'idle'
  | 'loading'
  | 'cached'
  | 'fresh'
  | 'error'
  | (string & {})

export interface DesktopFileNavigationController {
  currentEntry: Ref<DesktopFileEntry | null>
  currentPath: Ref<string | null>
  pendingSaveFailures: Ref<Record<string, DesktopFileNavigationSaveFailure>>
  breadcrumbPopover: Ref<{
    visible: boolean
    anchorPath: string | null
    rootPath: string | null
    activePath: string | null
    status: DesktopFileNavigationBreadcrumbPopoverStatus
  }>
  breadcrumbSegments: ComputedRef<Array<{
    kind: 'dir' | 'file'
    label: string
    relativePath: string
  }>>
  clearPendingSaveFailure: (relativePath: string | null | undefined) => void
  getDirectoryStatus: (
    rootPath: string | null | undefined,
  ) => DesktopFileNavigationBreadcrumbPopoverStatus
  getPendingSaveFailure: (relativePath: string | null | undefined) => DesktopFileNavigationSaveFailure | null
  getPopoverOptions: (rootPath: string | null | undefined) => Record<string, unknown>[]
  closeDirectoryPopover: () => void
  loadDirectoryBranch: (rootPath: string | null | undefined) => Promise<void>
  registerPreviewSource: (factory: () => {
    relativePath: string
    dirty: boolean
    draft?: string | null
    saveInBackground: () => Promise<void>
  } | null | undefined) => () => void
  openDirectoryPopover: (rootPath: string | null | undefined) => Promise<void>
  reset: (entry?: DesktopFileEntry | null) => void
  openEntry: (entry: DesktopFileEntry | null) => Promise<void>
  openRelativePath: (relativePath: string | null | undefined) => Promise<boolean>
}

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
  fileNavigation: DesktopFileNavigationController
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
