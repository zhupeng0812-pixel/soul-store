import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { matchesShortcut, parseShortcut } from '../src/desktop/commands/keymap.ts'

function createKeyboardEvent({
  key,
  ctrlKey = false,
  metaKey = false,
  shiftKey = false,
  altKey = false,
}) {
  return {
    key,
    ctrlKey,
    metaKey,
    shiftKey,
    altKey,
  }
}

test('toggle sidebar command uses Mod+B as the default shortcut', () => {
  const currentDir = path.dirname(fileURLToPath(import.meta.url))
  const source = fs.readFileSync(
    path.join(currentDir, '../src/desktop/commands/default-commands.ts'),
    'utf8',
  )

  assert.match(
    source,
    /id:\s*'app\.toggle-sidebar'[\s\S]*?defaultShortcut:\s*'Mod\+B'/,
  )
})

test('close window command uses Mod+W and stays available while typing', () => {
  const currentDir = path.dirname(fileURLToPath(import.meta.url))
  const source = fs.readFileSync(
    path.join(currentDir, '../src/desktop/commands/default-commands.ts'),
    'utf8',
  )

  assert.match(source, /const alwaysAvailable = \(\) => true/)
  assert.match(
    source,
    /id:\s*'app\.close-window'[\s\S]*?defaultShortcut:\s*'Mod\+W'[\s\S]*?when:\s*alwaysAvailable[\s\S]*?desktopApi\.app\.closeWindow\(\)/,
  )
})

test('toggle sidebar shortcut matches Ctrl/Cmd+B and rejects the legacy Shift+A binding', () => {
  const shortcut = parseShortcut('Mod+B')

  assert.equal(
    matchesShortcut(
      createKeyboardEvent({
        key: 'b',
        ctrlKey: true,
      }),
      shortcut,
      'windows',
    ),
    true,
  )

  assert.equal(
    matchesShortcut(
      createKeyboardEvent({
        key: 'b',
        metaKey: true,
      }),
      shortcut,
      'mac',
    ),
    true,
  )

  assert.equal(
    matchesShortcut(
      createKeyboardEvent({
        key: 'A',
        ctrlKey: true,
        shiftKey: true,
      }),
      shortcut,
      'windows',
    ),
    false,
  )

  assert.equal(
    matchesShortcut(
      createKeyboardEvent({
        key: 'A',
        metaKey: true,
        shiftKey: true,
      }),
      shortcut,
      'mac',
    ),
    false,
  )
})

test('close window shortcut matches Ctrl/Cmd+W without requiring extra modifiers', () => {
  const shortcut = parseShortcut('Mod+W')

  assert.equal(
    matchesShortcut(
      createKeyboardEvent({
        key: 'w',
        ctrlKey: true,
      }),
      shortcut,
      'windows',
    ),
    true,
  )

  assert.equal(
    matchesShortcut(
      createKeyboardEvent({
        key: 'w',
        metaKey: true,
      }),
      shortcut,
      'mac',
    ),
    true,
  )

  assert.equal(
    matchesShortcut(
      createKeyboardEvent({
        key: 'w',
        ctrlKey: true,
        shiftKey: true,
      }),
      shortcut,
      'windows',
    ),
    false,
  )
})

test('global default shortcuts are blocked while a text input has focus', () => {
  const currentDir = path.dirname(fileURLToPath(import.meta.url))
  const source = fs.readFileSync(
    path.join(currentDir, '../src/desktop/commands/default-commands.ts'),
    'utf8',
  )
  const blockedIds = [
    'app.open-settings',
    'app.open-command-palette',
    'app.open-quick-open',
    'app.open-search-entry',
    'app.request-remote-workspace',
  ]

  assert.match(source, /const whenNotTextInput = \(\{ isTextInput \}:[^)]*\) => !isTextInput/)

  for (const id of blockedIds) {
    assert.match(
      source,
      new RegExp(`id:\\s*'${id.replace('.', '\\.')}'[\\s\\S]*?when:\\s*whenNotTextInput`),
      `${id} should be guarded by whenNotTextInput`,
    )
  }
})


test('workspace mode shortcuts map to chat, split, file, and runtime in order', () => {
  const currentDir = path.dirname(fileURLToPath(import.meta.url))
  const source = fs.readFileSync(
    path.join(currentDir, '../src/desktop/views/DesktopWorkspaceView.vue'),
    'utf8',
  )

  assert.match(
    source,
    /id:\s*'workspace\.open-chat'[\s\S]*?defaultShortcut:\s*'Mod\+1'[\s\S]*?router\.push\(`\/desktop\/workspaces\/\$\{workspaceId\.value\}`\)/,
  )
  assert.match(
    source,
    /id:\s*'workspace\.open-split'[\s\S]*?defaultShortcut:\s*'Mod\+2'[\s\S]*?query:\s*\{\s*mode:\s*'split'\s*\}/,
  )
  assert.match(
    source,
    /id:\s*'workspace\.open-files'[\s\S]*?defaultShortcut:\s*'Mod\+3'[\s\S]*?router\.push\(`\/desktop\/workspaces\/\$\{workspaceId\.value\}\/files`\)/,
  )
  assert.match(
    source,
    /id:\s*'workspace\.open-runtime'[\s\S]*?defaultShortcut:\s*'Mod\+4'[\s\S]*?workspace\.value\?\.workspaceType !== 'remote_shell'/,
  )
})

test('workspace switching commands use dedicated shortcuts instead of reusing mode shortcuts', () => {
  const currentDir = path.dirname(fileURLToPath(import.meta.url))
  const source = fs.readFileSync(
    path.join(currentDir, '../src/desktop/commands/default-commands.ts'),
    'utf8',
  )

  assert.match(
    source,
    /id:\s*'workspace\.switch-next'[\s\S]*?defaultShortcut:\s*'Ctrl\+Tab'/,
  )
  assert.match(
    source,
    /id:\s*'workspace\.switch-prev'[\s\S]*?defaultShortcut:\s*'Ctrl\+Shift\+Tab'/,
  )
  assert.match(
    source,
    /id:\s*'workspace\.switch-last'[\s\S]*?defaultShortcut:\s*'Ctrl\+`'/,
  )
  assert.match(
    source,
    /id:\s*`workspace\.switch-to-index-\$\{index \+ 1\}`[\s\S]*?defaultShortcut:\s*`Mod\+Alt\+\$\{index \+ 1\}`/,
  )
})

test('workspace switching shortcuts are allowed outside the text-input guard but blocked while palette is open', () => {
  const currentDir = path.dirname(fileURLToPath(import.meta.url))
  const source = fs.readFileSync(
    path.join(currentDir, '../src/desktop/commands/default-commands.ts'),
    'utf8',
  )
  const commandContextSource = fs.readFileSync(
    path.join(currentDir, '../src/desktop/commands/command-types.ts'),
    'utf8',
  )
  const commandServiceSource = fs.readFileSync(
    path.join(currentDir, '../src/desktop/commands/use-desktop-commands.ts'),
    'utf8',
  )

  assert.match(commandContextSource, /paletteOpen:\s*boolean/)
  assert.match(commandServiceSource, /paletteOpen:\s*palette\.open/)
  assert.match(source, /const whenWorkspaceSwitcherReady = \(\{ paletteOpen \}:[^)]*\) => !paletteOpen/)
  assert.match(
    source,
    /id:\s*'workspace\.switch-next'[\s\S]*?when:\s*\(\{ workspaceId, paletteOpen \}\)\s*=>[\s\S]*?!paletteOpen/,
  )
  assert.doesNotMatch(
    source,
    /id:\s*'workspace\.switch-next'[\s\S]*?when:\s*whenNotTextInput/,
  )
})
