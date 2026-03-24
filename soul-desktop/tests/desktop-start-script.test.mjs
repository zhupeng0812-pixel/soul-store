import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'

test('desktop dev default entry is platform-aware and defaults to dev mode', async () => {
  const packageSource = await fs.readFile(new URL('../package.json', import.meta.url), 'utf8')
  const readmeSource = await fs.readFile(new URL('../README.md', import.meta.url), 'utf8')
  const scriptSource = await fs.readFile(new URL('../scripts/start-desktop.mjs', import.meta.url), 'utf8')
  const rootAgentsSource = await fs.readFile(new URL('../../AGENTS.md', import.meta.url), 'utf8')

  assert.match(packageSource, /"desktop:dev": "node \.\/scripts\/start-desktop\.mjs"/)
  assert.match(packageSource, /"desktop:dev:inspect": "node \.\/scripts\/start-desktop\.mjs --inspect"/)
  assert.match(packageSource, /"desktop:dev:generic": "concurrently -k/)
  assert.match(scriptSource, /function isWsl\(\)/)
  assert.match(scriptSource, /if \(process\.platform === 'win32' \|\| isWsl\(\)\) return 'windows'/)
  assert.match(scriptSource, /if \(process\.platform === 'darwin'\) return 'macos'/)
  assert.match(scriptSource, /return 'windows'/)
  assert.match(scriptSource, /spawn\(\s*'powershell\.exe'/)
  assert.match(scriptSource, /start-windows-electron\.ps1/)
  assert.match(scriptSource, /function toWindowsPath\(targetPath\)/)
  assert.match(scriptSource, /spawnSync\('wslpath', \['-w', targetPath\]/)
  assert.match(scriptSource, /mode=dev/)
  assert.match(readmeSource, /`desktop:dev` 现在是平台感知入口/)
  assert.match(readmeSource, /Windows \/ WSL：自动走 Windows 启动脚本/)
  assert.match(rootAgentsSource, /启动 `desktop` 时，默认使用 `dev` 模式/)
  assert.match(rootAgentsSource, /如果平台上下文不明确，默认按 Windows 处理/)
})
