import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import {
  DESKTOP_UPDATE_DEFAULT_CHANNEL,
  buildClientUpdateCheckUrl,
  createDesktopUpdateState,
  formatDownloadProgressDetail,
  normalizeServerOrigin,
  parseContentDispositionFilename,
  resolveAbsoluteUrl,
  resolveClientUpdateChannel,
  resolveClientUpdatePlatform,
} from '../electron/update-shared.mjs'

test('update helpers normalize server URLs and desktop target platforms', () => {
  assert.equal(normalizeServerOrigin(' https://soulstore.ciqtek.com/ '), 'https://soulstore.ciqtek.com')
  assert.equal(normalizeServerOrigin('https://soulstore.ciqtek.com/app///'), 'https://soulstore.ciqtek.com/app')
  assert.equal(normalizeServerOrigin('ftp://soulstore.ciqtek.com'), null)
  assert.equal(normalizeServerOrigin(''), null)
  assert.equal(resolveClientUpdatePlatform('win32'), 'windows')
  assert.equal(resolveClientUpdatePlatform('darwin'), 'macos')
  assert.equal(resolveClientUpdatePlatform('linux'), null)
  assert.equal(resolveClientUpdateChannel(''), DESKTOP_UPDATE_DEFAULT_CHANNEL)
  assert.equal(resolveClientUpdateChannel('beta'), 'beta')
  assert.equal(resolveClientUpdateChannel('BETA'), 'beta')
  assert.equal(resolveClientUpdateChannel('preview'), DESKTOP_UPDATE_DEFAULT_CHANNEL)
})

test('update helpers build soulstore update check URL and resolve download links', () => {
  assert.equal(
    buildClientUpdateCheckUrl('https://soulstore.ciqtek.com', {
      product: 'desktop',
      platform: 'windows',
      channel: 'stable',
      current_version: '0.1.3',
    }),
    'https://soulstore.ciqtek.com/api/v1/public/client-updates/check?product=desktop&platform=windows&channel=stable&current_version=0.1.3',
  )
  assert.equal(
    resolveAbsoluteUrl('https://soulstore.ciqtek.com', '/api/v1/public/client-release-assets/asset/download'),
    'https://soulstore.ciqtek.com/api/v1/public/client-release-assets/asset/download',
  )
  assert.equal(parseContentDispositionFilename('attachment; filename=\"SoulSetup.1.1.exe\"'), 'SoulSetup.1.1.exe')
})

test('update helpers format download progress with percent and byte sizes', () => {
  assert.equal(
    formatDownloadProgressDetail({ percent: 42.4, transferred: 42 * 1024 * 1024, total: 100 * 1024 * 1024 }),
    '正在下载更新… 42% (42.0 MB / 100 MB)',
  )
  assert.equal(formatDownloadProgressDetail({}), '正在下载更新…')
})

test('update helpers create a not-configured desktop update snapshot', () => {
  assert.deepEqual(createDesktopUpdateState('0.1.3'), {
    supported: false,
    currentVersion: '0.1.3',
    latestVersion: null,
    status: 'not_configured',
    detail: '当前未配置可用的服务端地址，无法检查更新。',
    releaseDate: null,
    downloadPercent: null,
    downloadedBytes: null,
    totalBytes: null,
    canInstall: false,
    upgradeNotes: null,
    downloadUrl: null,
    downloadPageUrl: null,
    downloadedFileName: null,
    downloadedFilePath: null,
  })
})

test('desktop update bridge exposes state, installation, and event hooks', async () => {
  const preloadSource = await fs.readFile(new URL('../electron/preload.mjs', import.meta.url), 'utf8')
  const apiSource = await fs.readFile(new URL('../src/desktop/api/desktop.ts', import.meta.url), 'utf8')
  const mainSource = await fs.readFile(new URL('../electron/main.mjs', import.meta.url), 'utf8')
  const typesSource = await fs.readFile(new URL('../src/desktop/types.ts', import.meta.url), 'utf8')

  assert.match(preloadSource, /getUpdateState: \(\) => ipcRenderer\.invoke\('desktop:app:get-update-state'\)/)
  assert.match(preloadSource, /installUpdate: \(\) => ipcRenderer\.invoke\('desktop:app:install-update'\)/)
  assert.match(preloadSource, /ipcRenderer\.on\('desktop:app:update-event', wrapped\)/)
  assert.match(apiSource, /getUpdateState: \(\) => bridge\(\)\.app\.getUpdateState\(\)/)
  assert.match(apiSource, /installUpdate: \(\) => bridge\(\)\.app\.installUpdate\(\)/)
  assert.match(apiSource, /onUpdate: \(listener: Parameters<DesktopBridge\['app'\]\['onUpdate'\]>\[0\]\)/)
  assert.match(mainSource, /ipcMain\.handle\('desktop:app:get-update-state', \(\) => getUpdateState\(\)\)/)
  assert.match(mainSource, /ipcMain\.handle\('desktop:app:install-update', \(\) => installDownloadedUpdate\(\)\)/)
  assert.match(mainSource, /mainWindow\?\.webContents\.send\('desktop:app:update-event', event\)/)
  assert.match(typesSource, /getUpdateState\(\): Promise<DesktopUpdateCheck>/)
  assert.match(typesSource, /installUpdate\(\): Promise<\{\s*ok: true\s*\}>/)
  assert.match(typesSource, /onUpdate\(listener: \(payload: DesktopUpdateCheck\) => void\): \(\) => void/)
  assert.match(typesSource, /\| 'checking'/)
  assert.match(typesSource, /\| 'downloading'/)
  assert.match(typesSource, /\| 'downloaded'/)
  assert.match(typesSource, /\| 'error'/)
})

test('settings view loads current update state separately from active checks', async () => {
  const settingsSource = await fs.readFile(
    new URL('../src/desktop/views/DesktopSettingsView.vue', import.meta.url),
    'utf8',
  )

  assert.match(settingsSource, /desktopApi\.app\.getUpdateState\(\)/)
  assert.match(settingsSource, /disposeUpdateListener = desktopApi\.app\.onUpdate\(\(nextUpdateInfo\) =>/)
  assert.match(settingsSource, /desktopApi\.app\.installUpdate\(\)/)
  assert.match(settingsSource, /desktopApi\.bridge\(\)\.env\.platform === 'darwin'/)
  assert.match(settingsSource, /最新版本/)
  assert.match(settingsSource, /下载进度/)
  assert.match(settingsSource, /打开安装包/)
  assert.match(settingsSource, /id: 'runtime',[\s\S]*label: '模型',[\s\S]*eyebrow: 'Model',/)
  assert.doesNotMatch(settingsSource, /label: 'Runtime \/ 模型'/)
})

test('desktop update manager uses soulstore public update APIs instead of generic feed metadata', async () => {
  const packageSource = await fs.readFile(new URL('../package.json', import.meta.url), 'utf8')
  const readmeSource = await fs.readFile(new URL('../README.md', import.meta.url), 'utf8')
  const managerSource = await fs.readFile(new URL('../electron/update-manager.mjs', import.meta.url), 'utf8')
  const startWindowsSource = await fs.readFile(new URL('../scripts/start-windows-electron.ps1', import.meta.url), 'utf8')

  assert.doesNotMatch(packageSource, /electron-updater/)
  assert.match(packageSource, /"desktop:pack:raw": "electron-builder"/)
  assert.match(packageSource, /"dmg"/)
  assert.match(packageSource, /"zip"/)
  assert.match(readmeSource, /\/api\/v1\/public\/client-updates\/check/)
  assert.match(managerSource, /buildClientUpdateCheckUrl/)
  assert.match(managerSource, /product: 'desktop'/)
  assert.match(managerSource, /resolveClientUpdateChannel\(process\.env\.SOUL_DESKTOP_UPDATE_CHANNEL\)/)
  assert.match(managerSource, /channel: updateChannel/)
  assert.match(managerSource, /download_url/)
  assert.match(managerSource, /open', \[filePath\]/)
  assert.match(managerSource, /msiexec\.exe/)
  assert.match(startWindowsSource, /ValidateSet\('stable', 'beta', 'internal'\)/)
  assert.match(startWindowsSource, /\$env:SOUL_DESKTOP_UPDATE_CHANNEL = \$UpdateChannel/)
})
