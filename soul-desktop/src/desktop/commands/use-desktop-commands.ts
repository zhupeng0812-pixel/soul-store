import { onBeforeUnmount, onMounted, reactive, provide, shallowRef } from 'vue'
import { useRoute, useRouter, type RouteLocationRaw } from 'vue-router'
import { createDesktopCommandRegistry } from './command-registry'
import {
  DesktopCommandContextKey,
  type DesktopCommandExecutionOptions,
  type DesktopCommandService,
} from './command-context'
import type {
  DesktopCommandDefinition,
  DesktopCommandExecutionContext,
  DesktopCommandPaletteMode,
  DesktopCommandPaletteState,
  DesktopPlatform,
  DesktopCommandScope,
  DesktopRegisteredCommand,
} from './command-types'
import { matchesShortcut } from './keymap'

const commandScopePriority: Record<DesktopCommandScope, number> = {
  global: 1,
  route: 2,
  workspace: 3,
}

function resolvePlatform(): DesktopPlatform {
  const platform = String((window as any).desktop?.env?.platform || '').toLowerCase()
  if (platform === 'darwin') return 'mac'
  if (platform === 'win32') return 'windows'
  if (platform === 'linux') return 'linux'
  return 'unknown'
}

function isEditableEventTarget(target: EventTarget | null) {
  if (!(target instanceof HTMLElement)) return false
  if (target.isContentEditable) return true
  return Boolean(
    target.closest(
      'input, textarea, select, [contenteditable="true"], [role="textbox"], .ProseMirror, .cm-content',
    ),
  )
}

function isScopeActive(command: DesktopRegisteredCommand, context: DesktopCommandExecutionContext) {
  if (command.scope === 'workspace') {
    return Boolean(context.workspaceId)
  }
  return true
}

function canRunCommand(command: DesktopRegisteredCommand, context: DesktopCommandExecutionContext) {
  if (!isScopeActive(command, context)) return false
  if (command.when) {
    return command.when(context)
  }
  return !context.isTextInput
}

export function provideDesktopCommandService() {
  const router = useRouter()
  const route = useRoute()
  const registry = createDesktopCommandRegistry()
  const commands = shallowRef<DesktopRegisteredCommand[]>(registry.getAll())
  const sidebarToggle = shallowRef<(() => void) | null>(null)
  const state = reactive({
    sidebarCollapsed: false,
    platform: resolvePlatform() as DesktopPlatform,
  })
  const palette = reactive<DesktopCommandPaletteState>({
    open: false,
    mode: 'commands',
    query: '',
  })

  const unsubscribe = registry.subscribe(() => {
    commands.value = registry.getAll()
  })

  function buildExecutionContext(
    options: DesktopCommandExecutionOptions = {},
  ): DesktopCommandExecutionContext {
    const target = options.target ?? options.event?.target ?? document.activeElement
    const isTextInput = options.isTextInput ?? isEditableEventTarget(target)

    return {
      currentRoute: route,
      routeName: route.name ? String(route.name) : null,
      routePath: route.path,
      workspaceId: typeof route.params.workspaceId === 'string' ? route.params.workspaceId : null,
      paletteOpen: palette.open,
      hideSidebar: Boolean(route.meta.hideSidebar),
      sidebarCollapsed: state.sidebarCollapsed,
      isTextInput,
      platform: state.platform,
      router,
      event: options.event,
      toggleSidebar: sidebarToggle.value || undefined,
      navigate: async (to: RouteLocationRaw) => {
        await router.push(to)
      },
      execute: async (id: string) =>
        executeCommand(id, {
          event: options.event,
          target,
          isTextInput,
        }),
      openPalette,
      closePalette,
    }
  }

  function canExecuteCommand(id: string, options: DesktopCommandExecutionOptions = {}) {
    const command = registry.get(id)
    if (!command) return false
    return canRunCommand(command, buildExecutionContext(options))
  }

  async function executeCommand(id: string, options: DesktopCommandExecutionOptions = {}) {
    const command = registry.get(id)
    if (!command) return false

    if (!canExecuteCommand(id, options)) return false

    const context = buildExecutionContext(options)
    await command.run(context)
    return true
  }

  async function handleKeyboardEvent(event: KeyboardEvent) {
    if (event.defaultPrevented || event.isComposing || event.repeat) {
      return false
    }

    const context = buildExecutionContext({ event })
    const matchedCommand = commands.value
      .filter(
        (command) =>
          command.shortcuts.some((shortcut) => matchesShortcut(event, shortcut, state.platform))
          && canRunCommand(command, context),
      )
      .sort((left, right) => commandScopePriority[right.scope] - commandScopePriority[left.scope])[0]

    if (!matchedCommand) {
      return false
    }

    event.preventDefault()
    event.stopPropagation()
    await matchedCommand.run(context)
    return true
  }

  function registerCommands(definitions: DesktopCommandDefinition[]) {
    return registry.register(definitions)
  }

  function openPalette(mode: DesktopCommandPaletteMode, query = '') {
    palette.mode = mode
    palette.query = query
    palette.open = true
  }

  function closePalette() {
    palette.open = false
  }

  function setPaletteQuery(query: string) {
    palette.query = query
  }

  function setSidebarCollapsed(collapsed: boolean) {
    state.sidebarCollapsed = collapsed
  }

  function setSidebarToggle(toggle: (() => void) | null) {
    sidebarToggle.value = toggle
  }

  function handleWindowKeydown(event: KeyboardEvent) {
    void handleKeyboardEvent(event)
  }

  onMounted(() => {
    window.addEventListener('keydown', handleWindowKeydown)
  })

  onBeforeUnmount(() => {
    unsubscribe()
    window.removeEventListener('keydown', handleWindowKeydown)
  })

  const service: DesktopCommandService = {
    commands,
    palette,
    registerCommands,
    executeCommand,
    canExecuteCommand,
    handleKeyboardEvent,
    getExecutionContext: buildExecutionContext,
    openPalette,
    closePalette,
    setPaletteQuery,
    setSidebarCollapsed,
    setSidebarToggle,
  }

  provide(DesktopCommandContextKey, service)

  return service
}
