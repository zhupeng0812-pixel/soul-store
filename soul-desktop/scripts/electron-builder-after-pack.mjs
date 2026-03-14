import { spawn } from 'node:child_process'
import { createHash } from 'node:crypto'
import { access, mkdir, readdir, rm, writeFile } from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import process from 'node:process'
import { Arch } from 'builder-util'

const RCEDIT_VERSION = '1.0.0'
const RCEDIT_ARCHIVE = 'rcedit-windows-2_0_0.zip'
const RCEDIT_SHA512 = 'NrBrX6M6qMG5vhUlMsD1P+byOfBq45KAD12Ono0lEfX8ynu3t0DmwJEMsRIjV/l0/SlptzM/eQXtY6+mOsvyjw=='
const RCEDIT_URL =
  `https://github.com/electron-userland/electron-builder-binaries/releases/download/win-codesign@${RCEDIT_VERSION}/${RCEDIT_ARCHIVE}`

function quotePowerShell(value) {
  return `'${value.replaceAll("'", "''")}'`
}

function run(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, {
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

async function exists(filePath) {
  try {
    await access(filePath)
    return true
  } catch {
    return false
  }
}

function getElectronBuilderCacheDir() {
  const cacheOverride = process.env.ELECTRON_BUILDER_CACHE?.trim()
  if (cacheOverride) {
    return path.resolve(cacheOverride)
  }

  const localAppData = process.env.LOCALAPPDATA?.trim()
  if (localAppData) {
    return path.join(localAppData, 'electron-builder', 'Cache')
  }

  return path.join(os.homedir(), 'AppData', 'Local', 'electron-builder', 'Cache')
}

async function hasRceditExecutables(dirPath) {
  return (await exists(path.join(dirPath, 'rcedit-x64.exe'))) && (await exists(path.join(dirPath, 'rcedit-ia32.exe')))
}

async function findRceditDir(rootDir, depth = 2) {
  if (!(await exists(rootDir))) {
    return null
  }
  if (await hasRceditExecutables(rootDir)) {
    return rootDir
  }
  if (depth <= 0) {
    return null
  }

  const entries = await readdir(rootDir, { withFileTypes: true })
  for (const entry of entries) {
    if (!entry.isDirectory()) {
      continue
    }
    const match = await findRceditDir(path.join(rootDir, entry.name), depth - 1)
    if (match) {
      return match
    }
  }

  return null
}

async function downloadRceditArchive(archivePath) {
  const response = await fetch(RCEDIT_URL)
  if (!response.ok) {
    throw new Error(`Failed to download RCEdit bundle: ${response.status} ${response.statusText}`)
  }

  const buffer = Buffer.from(await response.arrayBuffer())
  const checksum = createHash('sha512').update(buffer).digest('base64')
  if (checksum !== RCEDIT_SHA512) {
    throw new Error(`RCEdit bundle checksum mismatch: expected ${RCEDIT_SHA512}, got ${checksum}`)
  }

  await writeFile(archivePath, buffer)
}

async function extractZip(archivePath, destinationDir) {
  await rm(destinationDir, { recursive: true, force: true })
  await mkdir(destinationDir, { recursive: true })
  const command = `Expand-Archive -LiteralPath ${quotePowerShell(archivePath)} -DestinationPath ${quotePowerShell(destinationDir)} -Force`
  await run('powershell.exe', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-Command', command])
}

async function resolveRceditDir() {
  const overrideDir = process.env.SOUL_DESKTOP_RCEDIT_DIR?.trim()
  if (overrideDir && (await hasRceditExecutables(overrideDir))) {
    return overrideDir
  }

  const electronBuilderCacheDir = getElectronBuilderCacheDir()
  const cachedLegacyDir = await findRceditDir(path.join(electronBuilderCacheDir, 'winCodeSign'))
  if (cachedLegacyDir) {
    return cachedLegacyDir
  }

  const customCacheDir = path.join(electronBuilderCacheDir, 'soul-desktop-rcedit', RCEDIT_VERSION)
  const archivePath = path.join(customCacheDir, RCEDIT_ARCHIVE)
  const extractDir = path.join(customCacheDir, 'extract')

  const extractedDir = await findRceditDir(extractDir, 3)
  if (extractedDir) {
    return extractedDir
  }

  await mkdir(customCacheDir, { recursive: true })
  if (!(await exists(archivePath))) {
    await downloadRceditArchive(archivePath)
  }
  await extractZip(archivePath, extractDir)

  const bundledDir = await findRceditDir(extractDir, 3)
  if (!bundledDir) {
    throw new Error(`RCEdit bundle extracted but executables were not found in ${extractDir}`)
  }
  return bundledDir
}

function getRceditExecutable(rceditDir, arch) {
  if (arch === Arch.ia32) {
    return path.join(rceditDir, 'rcedit-ia32.exe')
  }
  return path.join(rceditDir, 'rcedit-x64.exe')
}

export default async function afterPack(context) {
  if (process.platform !== 'win32' || context.electronPlatformName !== 'win32') {
    return
  }

  const rceditDir = await resolveRceditDir()
  const rceditExecutable = getRceditExecutable(rceditDir, context.arch)
  const executablePath = path.join(context.appOutDir, `${context.packager.appInfo.productFilename}.exe`)
  const iconPath = path.join(context.packager.projectDir, 'public', 'favicon.ico')

  if (!(await exists(rceditExecutable))) {
    throw new Error(`RCEdit executable not found: ${rceditExecutable}`)
  }
  if (!(await exists(executablePath))) {
    throw new Error(`Packaged executable not found: ${executablePath}`)
  }
  if (!(await exists(iconPath))) {
    throw new Error(`Windows icon not found: ${iconPath}`)
  }

  const args = [executablePath, '--set-icon', iconPath]
  const companyName = context.packager.appInfo.companyName?.trim()
  if (companyName) {
    args.push('--set-version-string', 'CompanyName', companyName)
  }
  args.push('--set-version-string', 'FileDescription', context.packager.appInfo.productName)
  args.push('--set-version-string', 'ProductName', context.packager.appInfo.productName)

  await run(rceditExecutable, args)
  console.log(`[desktop:pack] Updated Windows executable icon: ${executablePath}`)
}
