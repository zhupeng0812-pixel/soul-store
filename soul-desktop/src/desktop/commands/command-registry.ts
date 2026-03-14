import type { DesktopCommandDefinition, DesktopRegisteredCommand } from './command-types'
import { parseShortcutList } from './keymap'

type RegistryListener = () => void

export class DesktopCommandRegistry {
  private readonly commands = new Map<string, DesktopRegisteredCommand>()
  private readonly order: string[] = []
  private readonly listeners = new Set<RegistryListener>()

  register(definitions: DesktopCommandDefinition[]) {
    const ids: string[] = []

    for (const definition of definitions) {
      if (this.commands.has(definition.id) || ids.includes(definition.id)) {
        throw new Error(`Desktop command "${definition.id}" is already registered`)
      }

      this.commands.set(definition.id, {
        ...definition,
        shortcuts: parseShortcutList(definition.defaultShortcut),
      })
      this.order.push(definition.id)
      ids.push(definition.id)
    }

    this.notify()

    return () => {
      if (!ids.length) return
      for (const id of ids) {
        this.commands.delete(id)
        const index = this.order.indexOf(id)
        if (index >= 0) {
          this.order.splice(index, 1)
        }
      }
      this.notify()
    }
  }

  get(id: string) {
    return this.commands.get(id) || null
  }

  getAll() {
    return this.order
      .map((id) => this.commands.get(id))
      .filter((command): command is DesktopRegisteredCommand => Boolean(command))
  }

  subscribe(listener: RegistryListener) {
    this.listeners.add(listener)
    return () => {
      this.listeners.delete(listener)
    }
  }

  private notify() {
    for (const listener of this.listeners) {
      listener()
    }
  }
}

export function createDesktopCommandRegistry() {
  return new DesktopCommandRegistry()
}
