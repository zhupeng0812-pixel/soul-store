import { spawn } from 'node:child_process'
import { access, readdir, rm } from 'node:fs/promises'
import { readFile } from 'node:fs/promises'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const projectRoot = path.resolve(scriptDir, '..')
const packageOutputDir = path.join(projectRoot, 'release')
const npmCmd = process.platform === 'win32' ? 'npm.cmd' : 'npm'
const packageJson = JSON.parse(await readFile(path.join(projectRoot, 'package.json'), 'utf-8'))
const supportedArchs = new Set(['arm64', 'x64', 'universal'])

function resolveRequestedArch() {
  const arg = process.argv[2]?.trim()
  const envArch = process.env.SOUL_DESKTOP_MAC_ARCH?.trim()
  const requested = arg || envArch || (process.arch === 'arm64' ? 'arm64' : 'x64')
  if (!supportedArchs.has(requested)) {
    throw new Error(`Unsupported mac arch "${requested}". Expected one of: ${[...supportedArchs].join(', ')}`)
  }
  return requested
}

function run(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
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
    const child = spawn(command, args, {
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

async function exists(targetPath) {
  try {
    await access(targetPath)
    return true
  } catch {
    return false
  }
}

async function cleanupMacArtifacts() {
  const directories = ['mac', 'mac-arm64', 'mac-universal']
  for (const dir of directories) {
    const target = path.join(packageOutputDir, dir)
    if (await exists(target)) {
      await rm(target, { recursive: true, force: true })
    }
  }

  if (!(await exists(packageOutputDir))) {
    return
  }

  const entries = await readdir(packageOutputDir, { withFileTypes: true })
  for (const entry of entries) {
    if (!entry.isFile()) {
      continue
    }
    if (entry.name === 'builder-debug.yml' || entry.name === 'latest-mac.yml') {
      await rm(path.join(packageOutputDir, entry.name), { force: true })
      continue
    }
    if (entry.name.endsWith('.dmg') || entry.name.endsWith('.zip')) {
      await rm(path.join(packageOutputDir, entry.name), { force: true })
    }
  }
}

function hasMacSigningConfig() {
  const keys = [
    'CSC_LINK',
    'CSC_NAME',
    'APPLE_ID',
    'APPLE_APP_SPECIFIC_PASSWORD',
    'APPLE_API_KEY',
    'APPLE_API_KEY_ID',
    'APPLE_API_ISSUER',
  ]
  return keys.some((key) => Boolean(process.env[key]))
}

function findArchFlag(arch) {
  if (arch === 'universal') {
    return '--universal'
  }
  return `--${arch}`
}

async function listAppBundles() {
  if (!(await exists(packageOutputDir))) {
    return []
  }

  const bundles = []
  const topEntries = await readdir(packageOutputDir, { withFileTypes: true })
  for (const entry of topEntries) {
    if (!entry.isDirectory() || !entry.name.startsWith('mac')) {
      continue
    }
    const nestedDir = path.join(packageOutputDir, entry.name)
    const nestedEntries = await readdir(nestedDir, { withFileTypes: true })
    for (const nestedEntry of nestedEntries) {
      if (nestedEntry.isDirectory() && nestedEntry.name.endsWith('.app')) {
        bundles.push(path.join(nestedDir, nestedEntry.name))
      }
    }
  }
  return bundles
}

async function verifyMacArtifacts({ signed }) {
  if (!(await exists(packageOutputDir))) {
    throw new Error(`macOS package output directory is missing: ${packageOutputDir}`)
  }

  const entries = await readdir(packageOutputDir, { withFileTypes: true })
  const dmgArtifacts = entries.filter((entry) => entry.isFile() && entry.name.endsWith('.dmg'))
  const zipArtifacts = entries.filter((entry) => entry.isFile() && entry.name.endsWith('.zip'))
  const appBundles = await listAppBundles()

  if (dmgArtifacts.length === 0) {
    throw new Error(`No macOS DMG artifact found in ${packageOutputDir}`)
  }
  if (zipArtifacts.length === 0) {
    throw new Error(`No macOS ZIP artifact found in ${packageOutputDir}`)
  }
  if (appBundles.length === 0) {
    throw new Error(`No packaged .app bundle found in ${packageOutputDir}`)
  }

  console.log('[desktop:pack:mac] Artifacts ready:')
  for (const artifact of [...dmgArtifacts, ...zipArtifacts]) {
    console.log(`- ${path.join(packageOutputDir, artifact.name)}`)
  }
  for (const bundle of appBundles) {
    console.log(`- ${bundle}`)
  }

  if (!signed) {
    console.warn('[desktop:pack:mac] No Apple Developer ID configuration detected. Artifacts are for local validation only and are not notarized for distribution.')
    return
  }

  for (const bundle of appBundles) {
    await run('codesign', ['--verify', '--deep', '--strict', bundle])
    await capture('spctl', ['--assess', '--type', 'exec', bundle])
  }
  console.log('[desktop:pack:mac] macOS code signing verification passed.')
}

async function main() {
  if (process.platform !== 'darwin') {
    throw new Error('macOS packaging must be run on a macOS host.')
  }

  const requestedArch = resolveRequestedArch()
  const hasSigningConfig = hasMacSigningConfig()
  const buildEnv = { ...process.env }

  if (!hasSigningConfig) {
    buildEnv.CSC_IDENTITY_AUTO_DISCOVERY = 'false'
  }

  console.log(`[desktop:pack:mac] Building ${packageJson.name} ${packageJson.version} for ${requestedArch}`)
  if (!hasSigningConfig) {
    console.warn('[desktop:pack:mac] Apple Developer ID credentials were not found. Building local-validation artifacts without notarization.')
  }

  await run(npmCmd, ['run', 'build'])
  await run(npmCmd, ['run', 'desktop:icon:mac'])
  await cleanupMacArtifacts()
  await run(
    npmCmd,
    ['run', 'desktop:pack:raw', '--', '--mac', findArchFlag(requestedArch)],
    { env: buildEnv },
  )
  await verifyMacArtifacts({ signed: hasSigningConfig })
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error))
  process.exit(1)
})
