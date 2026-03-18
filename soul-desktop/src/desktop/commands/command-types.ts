import type { RouteLocationNormalizedLoaded, RouteLocationRaw, Router } from 'vue-router'

export type DesktopCommandScope = 'global' | 'route' | 'workspace'
export type DesktopPlatform = 'mac' | 'windows' | 'linux' | 'unknown'
export type DesktopCommandPaletteMode = 'commands' | 'quick-open' | 'search' | 'help'

export interface DesktopCommandPaletteState {
  open: boolean
  mode: DesktopCommandPaletteMode
  query: string
}

export interface DesktopParsedShortcut {
  source: string
  key: string
  mod: boolean
  ctrl: boolean
  meta: boolean
  alt: boolean
  shift: boolean
}

export interface DesktopCommandExecutionContext {
  currentRoute: RouteLocationNormalizedLoaded
  routeName: string | null
  routePath: string
  workspaceId: string | null
  paletteOpen: boolean
  hideSidebar: boolean
  sidebarCollapsed: boolean
  isTextInput: boolean
  platform: DesktopPlatform
  router: Router
  event?: KeyboardEvent
  toggleSidebar?: () => void
  navigate: (to: RouteLocationRaw) => Promise<void>
  execute: (id: string) => Promise<boolean>
  openPalette: (mode: DesktopCommandPaletteMode, query?: string) => void
  closePalette: () => void
}

export interface DesktopCommandDefinition {
  id: string
  title: string
  description?: string
  scope: DesktopCommandScope
  defaultShortcut?: string | string[]
  aliases?: string[]
  when?: (context: DesktopCommandExecutionContext) => boolean
  run: (context: DesktopCommandExecutionContext) => void | Promise<void>
}

export interface DesktopRegisteredCommand extends DesktopCommandDefinition {
  shortcuts: DesktopParsedShortcut[]
}
