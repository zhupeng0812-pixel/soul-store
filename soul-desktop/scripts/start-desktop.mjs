import { spawn } from 'node:child_process'
import { spawnSync } from 'node:child_process'
import { fileURLToPath } from 'node:url'
import path from 'node:path'
import os from 'node:os'

function isWsl() {
  if (process.platform !== 'linux') return false
  const release = os.release().toLowerCase()
  return release.includes('microsoft') || Boolean(process.env.WSL_DISTRO_NAME) || Boolean(process.env.WSL_INTEROP)
}

function parseArgs(argv) {
  let inspect = false
  let explicitPlatform = null
  const forwardedArgs = []

  for (const arg of argv) {
    if (arg === '--inspect') {
      inspect = true
      continue
    }
    if (arg === '--windows') {
      explicitPlatform = 'windows'
      continue
    }
    if (arg === '--macos') {
      explicitPlatform = 'macos'
      continue
    }
    if (arg === '--linux') {
      explicitPlatform = 'linux'
      continue
    }
    if (arg.startsWith('--platform=')) {
      const value = arg.slice('--platform='.length).trim().toLowerCase()
      if (value === 'windows' || value === 'macos' || value === 'linux') {
        explicitPlatform = value
        continue
      }
    }
    forwardedArgs.push(arg)
  }

  return { inspect, explicitPlatform, forwardedArgs }
}

function resolveTargetPlatform(explicitPlatform) {
  if (explicitPlatform) return explicitPlatform
  if (process.platform === 'win32' || isWsl()) return 'windows'
  if (process.platform === 'darwin') return 'macos'
  if (process.platform === 'linux') return 'linux'
  return 'windows'
}

function resolveScriptName(targetPlatform, inspect) {
  if (targetPlatform === 'windows') {
    return inspect ? 'desktop:dev:windows:inspect' : 'desktop:dev:windows'
  }
  return inspect ? 'desktop:dev:generic:inspect' : 'desktop:dev:generic'
}

function toWindowsPath(targetPath) {
  if (process.platform === 'win32') return targetPath
  if (!isWsl()) return targetPath
  const result = spawnSync('wslpath', ['-w', targetPath], {
    encoding: 'utf8',
  })
  if (result.status === 0) {
    return String(result.stdout || '').trim() || targetPath
  }
  return targetPath
}

const { inspect, explicitPlatform, forwardedArgs } = parseArgs(process.argv.slice(2))
const targetPlatform = resolveTargetPlatform(explicitPlatform)
const scriptName = resolveScriptName(targetPlatform, inspect)
console.log(`[desktop:dev] target=${targetPlatform} mode=dev script=${scriptName}`)
const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const projectRoot = path.resolve(scriptDir, '..')
const windowsStartScriptPath = toWindowsPath(path.join(projectRoot, 'scripts', 'start-windows-electron.ps1'))

const child =
  targetPlatform === 'windows'
    ? spawn(
        'powershell.exe',
        [
          '-NoProfile',
          '-ExecutionPolicy',
          'Bypass',
          '-File',
          windowsStartScriptPath,
          ...(inspect ? ['-OpenDevTools'] : []),
          ...forwardedArgs,
        ],
        {
          cwd: process.cwd(),
          stdio: 'inherit',
          env: process.env,
        },
      )
    : spawn(
        process.platform === 'win32' ? 'npm.cmd' : 'npm',
        [
          'run',
          inspect ? 'desktop:dev:generic:inspect' : 'desktop:dev:generic',
          ...(forwardedArgs.length ? ['--', ...forwardedArgs] : []),
        ],
        {
          cwd: process.cwd(),
          stdio: 'inherit',
          env: process.env,
        },
      )

child.on('exit', (code, signal) => {
  if (signal) {
    process.kill(process.pid, signal)
    return
  }
  process.exit(code ?? 0)
})

child.on('error', (error) => {
  console.error(`[desktop:dev] failed to launch ${scriptName}:`, error)
  process.exit(1)
})
