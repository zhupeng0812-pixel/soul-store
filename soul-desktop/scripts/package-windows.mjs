import { spawn } from 'node:child_process'
import { access, rm } from 'node:fs/promises'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const projectRoot = path.resolve(scriptDir, '..')
const packageOutputDir = path.join(projectRoot, 'release')
const isWindows = process.platform === 'win32'
const npmCmd = isWindows ? 'npm.cmd' : 'npm'
const packageJson = JSON.parse(await readFile(path.join(projectRoot, 'package.json'), 'utf-8'))
const appVersion = String(packageJson.version || '').trim() || '0.1.0'
const setupExecutableName = `soul-desktop Setup ${appVersion}.exe`
const setupBlockMapName = `${setupExecutableName}.blockmap`

function quoteCmdArg(value) {
  if (/^[A-Za-z0-9_./:\\=-]+$/.test(value)) {
    return value
  }
  return `"${value.replaceAll('"', '""')}"`
}

function quotePowerShell(value) {
  return `'${value.replaceAll("'", "''")}'`
}

function resolveSpawn(command, args) {
  if (isWindows && command.toLowerCase().endsWith('.cmd')) {
    const shellCommand = [quoteCmdArg(command), ...args.map(quoteCmdArg)].join(' ')
    return {
      command: process.env.ComSpec || 'cmd.exe',
      args: ['/d', '/s', '/c', shellCommand],
    }
  }

  return { command, args }
}

function run(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    const resolved = resolveSpawn(command, args)
    const child = spawn(resolved.command, resolved.args, {
      cwd: projectRoot,
      stdio: 'inherit',
      shell: false,
      ...options,
    })

    child.on('error', reject)
    child.on('exit', (code) => {
      if (code === 0) {
        resolve()
        return
      }
      reject(new Error(`${command} ${args.join(' ')} exited with code ${code ?? 'unknown'}`))
    })
  })
}

function capture(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    let stdout = ''
    let stderr = ''
    const resolved = resolveSpawn(command, args)
    const child = spawn(resolved.command, resolved.args, {
      cwd: projectRoot,
      stdio: ['ignore', 'pipe', 'pipe'],
      shell: false,
      ...options,
    })

    child.stdout.on('data', (chunk) => {
      stdout += chunk.toString()
    })
    child.stderr.on('data', (chunk) => {
      stderr += chunk.toString()
    })

    child.on('error', reject)
    child.on('exit', (code) => {
      if (code === 0) {
        resolve(stdout.trim())
        return
      }
      reject(new Error(stderr.trim() || `${command} ${args.join(' ')} exited with code ${code ?? 'unknown'}`))
    })
  })
}

async function exists(filePath) {
  try {
    await access(filePath)
    return true
  } catch {
    return false
  }
}

async function cleanupWindowsArtifacts() {
  const cleanupTargets = [
    path.join(packageOutputDir, 'win-unpacked'),
    path.join(packageOutputDir, 'builder-debug.yml'),
    path.join(packageOutputDir, setupExecutableName),
    path.join(packageOutputDir, setupBlockMapName),
  ]

  for (const target of cleanupTargets) {
    if (await exists(target)) {
      await rm(target, { recursive: true, force: true })
    }
  }
}

async function generateWindowsIcon() {
  const scriptPath = path.join(projectRoot, 'scripts', 'generate-windows-icon.ps1')
  await run('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', scriptPath])
}

async function getAuthenticodeStatus(filePath) {
  const script = [
    '$signature = Get-AuthenticodeSignature -FilePath',
    quotePowerShell(filePath),
    '| Select-Object Path, Status, StatusMessage;',
    '$signature | ConvertTo-Json -Compress',
  ].join(' ')
  const raw = await capture('powershell.exe', [
    '-NoProfile',
    '-ExecutionPolicy',
    'Bypass',
    '-Command',
    script,
  ])

  return JSON.parse(raw)
}

function hasWindowsSigningConfig() {
  const keys = [
    'CSC_LINK',
    'WIN_CSC_LINK',
    'CSC_NAME',
    'WIN_CSC_KEY_PASSWORD',
    'AZURE_TENANT_ID',
    'AZURE_CLIENT_ID',
    'AZURE_CLIENT_SECRET',
  ]
  return keys.some((key) => Boolean(process.env[key]))
}

async function verifyWindowsArtifacts() {
  const artifactPaths = [
    path.join(packageOutputDir, setupExecutableName),
    path.join(packageOutputDir, 'win-unpacked', 'soul-desktop.exe'),
  ]
  const existingArtifacts = []

  for (const artifactPath of artifactPaths) {
    if (await exists(artifactPath)) {
      existingArtifacts.push(artifactPath)
    }
  }

  if (existingArtifacts.length === 0) {
    throw new Error(`No Windows artifacts found in ${packageOutputDir}`)
  }

  const signatures = await Promise.all(existingArtifacts.map(getAuthenticodeStatus))
  const invalidSignatures = signatures.filter((item) => item.Status !== 0 && item.Status !== 'Valid')

  if (invalidSignatures.length === 0) {
    console.log('Windows package signatures verified.')
    return
  }

  console.error('')
  console.error('Windows package was built but is not digitally signed.')
  console.error('Smart App Control or SmartScreen can block these artifacts on end-user machines.')
  for (const item of invalidSignatures) {
    console.error(`- ${item.Path}: ${item.StatusMessage || item.Status}`)
  }

  if (process.env.SOUL_ALLOW_UNSIGNED === '1') {
    console.error('')
    console.error('SOUL_ALLOW_UNSIGNED=1 is set, keeping unsigned artifacts for local-only testing.')
    return
  }

  console.error('')
  console.error('Provide a trusted Windows code-signing configuration and rebuild.')
  console.error('electron-builder can consume CSC_LINK / WIN_CSC_LINK, or a Trusted Signing setup.')
  console.error('If you only need a local unsigned build, rerun with: npm run desktop:pack:unsigned')
  process.exitCode = 1
}

async function main() {
  if (isWindows && !hasWindowsSigningConfig()) {
    console.warn('No Windows signing environment detected. A successful build may still be blocked by Smart App Control.')
  }

  if (isWindows) {
    await generateWindowsIcon()
  }
  await run(npmCmd, ['run', 'build'])
  if (isWindows) {
    await cleanupWindowsArtifacts()
  }
  await run(npmCmd, ['run', 'desktop:pack:raw'])

  if (isWindows) {
    await verifyWindowsArtifacts()
  }

  if (process.exitCode && process.exitCode !== 0) {
    process.exit(process.exitCode)
  }
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error))
  process.exit(1)
})
