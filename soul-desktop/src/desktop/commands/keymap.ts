import type { DesktopParsedShortcut, DesktopPlatform } from './command-types'

const modifierAliases = new Map<string, keyof Pick<DesktopParsedShortcut, 'mod' | 'ctrl' | 'meta' | 'alt' | 'shift'>>([
  ['mod', 'mod'],
  ['cmd/ctrl', 'mod'],
  ['ctrl/cmd', 'mod'],
  ['cmdorctrl', 'mod'],
  ['commandorcontrol', 'mod'],
  ['cmd', 'meta'],
  ['command', 'meta'],
  ['meta', 'meta'],
  ['ctrl', 'ctrl'],
  ['control', 'ctrl'],
  ['alt', 'alt'],
  ['option', 'alt'],
  ['shift', 'shift'],
])

const keyAliases = new Map<string, string>([
  ['esc', 'escape'],
  ['escape', 'escape'],
  ['return', 'enter'],
  ['enter', 'enter'],
  ['space', 'space'],
  ['spacebar', 'space'],
  ['comma', ','],
  ['period', '.'],
  ['dot', '.'],
  ['slash', '/'],
  ['backslash', '\\'],
  ['backquote', '`'],
  ['grave', '`'],
  ['minus', '-'],
  ['hyphen', '-'],
  ['equal', '='],
  ['plus', '+'],
  ['semicolon', ';'],
  ['quote', "'"],
  ['apostrophe', "'"],
  ['leftbracket', '['],
  ['rightbracket', ']'],
  ['arrowup', 'arrowup'],
  ['arrowdown', 'arrowdown'],
  ['arrowleft', 'arrowleft'],
  ['arrowright', 'arrowright'],
  ['up', 'arrowup'],
  ['down', 'arrowdown'],
  ['left', 'arrowleft'],
  ['right', 'arrowright'],
  ['tab', 'tab'],
  ['delete', 'delete'],
  ['backspace', 'backspace'],
])

function normalizeToken(token: string) {
  return token.trim().toLowerCase().replace(/\s+/g, '')
}

function normalizeShortcutKeyToken(token: string) {
  const normalized = normalizeToken(token)
  if (!normalized) {
    throw new Error('Shortcut key is empty')
  }
  if (keyAliases.has(normalized)) {
    return keyAliases.get(normalized) || normalized
  }
  if (normalized.length === 1) {
    return normalized
  }
  return normalized
}

function normalizeKeyboardKey(key: string) {
  if (key === ' ') return 'space'
  const normalized = key.trim().toLowerCase()
  if (keyAliases.has(normalized)) {
    return keyAliases.get(normalized) || normalized
  }
  return normalized.length === 1 ? normalized : normalized.replace(/\s+/g, '')
}

export function parseShortcut(source: string): DesktopParsedShortcut {
  const parsed: DesktopParsedShortcut = {
    source,
    key: '',
    mod: false,
    ctrl: false,
    meta: false,
    alt: false,
    shift: false,
  }

  const tokens = source.split('+').map((token) => token.trim()).filter(Boolean)
  if (!tokens.length) {
    throw new Error('Shortcut is empty')
  }

  for (const token of tokens) {
    const normalizedToken = normalizeToken(token)
    const modifier = modifierAliases.get(normalizedToken)
    if (modifier) {
      parsed[modifier] = true
      continue
    }

    if (parsed.key) {
      throw new Error(`Shortcut "${source}" has more than one primary key`)
    }
    parsed.key = normalizeShortcutKeyToken(token)
  }

  if (!parsed.key) {
    throw new Error(`Shortcut "${source}" is missing a primary key`)
  }

  return parsed
}

export function parseShortcutList(shortcuts?: string | string[]) {
  if (!shortcuts) return [] as DesktopParsedShortcut[]
  const values = Array.isArray(shortcuts) ? shortcuts : [shortcuts]
  return values.filter(Boolean).map((value) => parseShortcut(value))
}

export function matchesShortcut(
  event: KeyboardEvent,
  shortcut: DesktopParsedShortcut,
  platform: DesktopPlatform,
) {
  const isMac = platform === 'mac'
  const expectedMeta = shortcut.mod ? isMac : shortcut.meta
  const expectedCtrl = shortcut.mod ? !isMac : shortcut.ctrl

  if (event.metaKey !== expectedMeta) return false
  if (event.ctrlKey !== expectedCtrl) return false
  if (event.altKey !== shortcut.alt) return false
  if (event.shiftKey !== shortcut.shift) return false

  return normalizeKeyboardKey(event.key) === shortcut.key
}

export function formatShortcutLabel(shortcut: string | DesktopParsedShortcut, platform: DesktopPlatform) {
  const parsed = typeof shortcut === 'string' ? parseShortcut(shortcut) : shortcut
  const isMac = platform === 'mac'
  const parts: string[] = []

  if (parsed.mod) {
    parts.push(isMac ? 'Cmd' : 'Ctrl')
  } else {
    if (parsed.ctrl) parts.push('Ctrl')
    if (parsed.meta) parts.push('Cmd')
  }

  if (parsed.alt) parts.push(isMac ? 'Option' : 'Alt')
  if (parsed.shift) parts.push('Shift')

  const keyLabel = parsed.key === 'space'
    ? 'Space'
    : parsed.key.length === 1
      ? parsed.key.toUpperCase()
      : parsed.key.replace(/^arrow/, 'Arrow ').replace(/\b\w/g, (value) => value.toUpperCase())

  parts.push(keyLabel)
  return parts.join('+')
}
