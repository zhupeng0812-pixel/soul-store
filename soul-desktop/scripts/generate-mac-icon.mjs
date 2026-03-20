import { spawn } from 'node:child_process'
import { cp, mkdir, mkdtemp, rm } from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'
import process from 'node:process'
import { fileURLToPath } from 'node:url'

const scriptDir = path.dirname(fileURLToPath(import.meta.url))
const projectRoot = path.resolve(scriptDir, '..')
const sourceSvg = path.join(projectRoot, 'public', 'favicon.svg')
const outputDir = path.join(projectRoot, '.build-assets', 'mac')
const outputIcon = path.join(outputDir, 'icon.icns')
const systemFallbackIcon = '/System/Library/CoreServices/CoreTypes.bundle/Contents/Resources/GenericApplicationIcon.icns'

const iconsetEntries = [
  ['icon_16x16.png', 16],
  ['icon_16x16@2x.png', 32],
  ['icon_32x32.png', 32],
  ['icon_32x32@2x.png', 64],
  ['icon_128x128.png', 128],
  ['icon_128x128@2x.png', 256],
  ['icon_256x256.png', 256],
  ['icon_256x256@2x.png', 512],
  ['icon_512x512.png', 512],
  ['icon_512x512@2x.png', 1024],
]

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

async function renderBasePng(targetPath) {
  try {
    await run('rsvg-convert', ['-w', '1024', '-h', '1024', sourceSvg, '-o', targetPath])
    return
  } catch (error) {
    const detail = error instanceof Error ? error.message : String(error)
    console.warn(`[desktop:icon] rsvg-convert unavailable or failed, falling back to sips: ${detail}`)
  }

  await run('sips', ['-s', 'format', 'png', '-z', '1024', '1024', sourceSvg, '--out', targetPath])
}

async function createIcns(iconsetDir) {
  try {
    await run('iconutil', ['-c', 'icns', iconsetDir, '--output', outputIcon])
    return 'generated'
  } catch (error) {
    const detail = error instanceof Error ? error.message : String(error)
    console.warn(`[desktop:icon] iconutil rejected generated iconset, falling back to system icon: ${detail}`)
  }

  await cp(systemFallbackIcon, outputIcon)
  return 'fallback'
}

async function main() {
  if (process.platform !== 'darwin') {
    throw new Error('Mac icon generation only runs on macOS hosts.')
  }

  await mkdir(outputDir, { recursive: true })
  const tempRoot = await mkdtemp(path.join(os.tmpdir(), 'soul-desktop-icon-'))
  const iconsetDir = path.join(tempRoot, 'icon.iconset')
  const basePng = path.join(tempRoot, 'icon-1024.png')

  try {
    await mkdir(iconsetDir, { recursive: true })
    await renderBasePng(basePng)

    for (const [filename, size] of iconsetEntries) {
      const targetPath = path.join(iconsetDir, filename)
      if (size === 1024) {
        await cp(basePng, targetPath)
        continue
      }
      await run('sips', ['-z', String(size), String(size), basePng, '--out', targetPath])
    }

    const mode = await createIcns(iconsetDir)
    if (mode === 'generated') {
      console.log(`[desktop:icon] Generated macOS icon at ${outputIcon}`)
    } else {
      console.warn(`[desktop:icon] Using fallback macOS icon at ${outputIcon}`)
    }
  } finally {
    await rm(tempRoot, { recursive: true, force: true })
  }
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error))
  process.exit(1)
})
