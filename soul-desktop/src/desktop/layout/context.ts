import { inject, type InjectionKey, type Ref } from 'vue'

export interface DesktopTitlebarWorkspaceSummary {
  workspaceName: string
  connectionStatus: string
  connectionStatusType: 'default' | 'success' | 'error'
}

export interface DesktopLayoutChromeContextValue {
  sidebarCollapsed: Ref<boolean>
  toggleSidebar: () => void
  titlebarWorkspaceSummary: Ref<DesktopTitlebarWorkspaceSummary | null>
  setTitlebarWorkspaceSummary: (
    summary: DesktopTitlebarWorkspaceSummary | null,
  ) => void
}

export const DesktopLayoutChromeContextKey: InjectionKey<DesktopLayoutChromeContextValue> = Symbol(
  'DesktopLayoutChromeContext',
)

export function useDesktopLayoutChrome() {
  const context = inject(DesktopLayoutChromeContextKey, null)
  if (!context) {
    throw new Error('DesktopLayoutChromeContext is not available')
  }
  return context
}
