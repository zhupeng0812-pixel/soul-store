import type { ShallowRef, InjectionKey } from 'vue'
import { inject } from 'vue'
import type {
  DesktopCommandDefinition,
  DesktopCommandExecutionContext,
  DesktopCommandPaletteMode,
  DesktopCommandPaletteState,
  DesktopRegisteredCommand,
} from './command-types'

export interface DesktopCommandExecutionOptions {
  event?: KeyboardEvent
  target?: EventTarget | null
  isTextInput?: boolean
}

export interface DesktopCommandService {
  commands: ShallowRef<DesktopRegisteredCommand[]>
  palette: DesktopCommandPaletteState
  registerCommands: (definitions: DesktopCommandDefinition[]) => () => void
  executeCommand: (id: string, options?: DesktopCommandExecutionOptions) => Promise<boolean>
  canExecuteCommand: (id: string, options?: DesktopCommandExecutionOptions) => boolean
  handleKeyboardEvent: (event: KeyboardEvent) => Promise<boolean>
  getExecutionContext: (options?: DesktopCommandExecutionOptions) => DesktopCommandExecutionContext
  openPalette: (mode: DesktopCommandPaletteMode, query?: string) => void
  closePalette: () => void
  setPaletteQuery: (query: string) => void
  setSidebarCollapsed: (collapsed: boolean) => void
  setSidebarToggle: (toggle: (() => void) | null) => void
}

export const DesktopCommandContextKey: InjectionKey<DesktopCommandService> = Symbol(
  'DesktopCommandContext',
)

export function useDesktopCommands() {
  const service = inject(DesktopCommandContextKey, null)
  if (!service) {
    throw new Error('DesktopCommandContext is not available')
  }
  return service
}
