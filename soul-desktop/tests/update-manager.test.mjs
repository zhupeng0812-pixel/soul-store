import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import {
  createDesktopUpdateState,
  formatDownloadProgressDetail,
  normalizeUpdateBaseUrl,
} from '../electron/update-shared.mjs'

test('update helpers normalize generic feed URLs', () => {
  assert.equal(normalizeUpdateBaseUrl(' https://downloads.example.com/desktop/ '), 'https://downloads.example.com/desktop')
  assert.equal(normalizeUpdateBaseUrl('http://downloads.example.com/desktop///'), 'http://downloads.example.com/desktop')
  assert.equal(normalizeUpdateBaseUrl('ftp://downloads.example.com/desktop'), null)
  assert.equal(normalizeUpdateBaseUrl(''), null)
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
    detail: '当前版本未接入自动更新发布通道，请使用安装包手动升级。',
    releaseDate: null,
    downloadPercent: null,
    downloadedBytes: null,
    totalBytes: null,
    canInstall: false,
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
  assert.match(settingsSource, /最新版本/)
  assert.match(settingsSource, /下载进度/)
  assert.match(settingsSource, /重启安装更新/)
})

test('electron-builder config enables generic update metadata for windows and mac packaging', async () => {
  const packageSource = await fs.readFile(new URL('../package.json', import.meta.url), 'utf8')
  const configSource = await fs.readFile(new URL('../electron-builder.config.cjs', import.meta.url), 'utf8')

  assert.match(packageSource, /"electron-updater": "\^6\.8\.3"/)
  assert.match(packageSource, /"desktop:pack:raw": "electron-builder --config \.\/electron-builder\.config\.cjs"/)
  assert.match(packageSource, /"dmg"/)
  assert.match(packageSource, /"zip"/)
  assert.match(configSource, /SOUL_DESKTOP_UPDATE_BASE_URL/)
  assert.match(configSource, /generateUpdatesFilesForAllChannels = true/)
  assert.match(configSource, /provider: 'generic'/)
})
