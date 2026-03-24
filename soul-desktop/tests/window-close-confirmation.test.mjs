import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('main process intercepts close shortcuts and prompts before exit', async () => {
  const source = await fs.readFile(
    new URL('../electron/main.mjs', import.meta.url),
    'utf8',
  )

  assert.match(source, /let appQuitRequested = false/)
  assert.match(source, /function isCloseWindowShortcut\(input\) \{/)
  assert.match(source, /const key = String\(input\.key \|\| ''\)\.toLowerCase\(\)/)
  assert.match(source, /return key === 'w'/)
  assert.match(source, /function requestDesktopWindowClose\(targetWindow = getActiveDesktopWindow\(\)\) \{/)
  assert.match(source, /function interceptCloseWindowShortcut\(event, input, targetWindow = getActiveDesktopWindow\(\)\) \{/)
  assert.match(source, /function registerWindowCloseConfirmation\(window\) \{/)
  assert.match(source, /dialog\.showMessageBox\(window, \{/)
  assert.match(source, /title: '确认退出'/)
  assert.match(source, /message: '确定要退出 Soul Desktop 吗？'/)
  assert.match(source, /buttons: \['退出', '取消'\]/)
  assert.match(source, /contents\.on\('before-input-event', \(event, input\) => \{\s*interceptCloseWindowShortcut\(event, input\)/)
  assert.match(source, /window\.webContents\.on\('before-input-event', \(event, input\) => \{\s*interceptCloseWindowShortcut\(event, input, window\)/)
  assert.match(source, /ipcMain\.handle\('desktop:app:window-close', \(\) => \{\s*requestDesktopWindowClose\(\)/)
  assert.match(source, /app\.on\('before-quit', \(\) => \{\s*appQuitRequested = true/)
})
