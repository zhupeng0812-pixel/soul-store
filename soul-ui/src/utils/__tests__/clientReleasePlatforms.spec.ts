import { describe, expect, it } from 'vitest'
import type { ClientReleaseAssetResponse, ClientReleaseResponse } from '../../types'
import { buildReleasePlatformSlots, resolvePreferredPlatformForNewAsset } from '../clientReleasePlatforms'

function createAsset(overrides: Partial<ClientReleaseAssetResponse>): ClientReleaseAssetResponse {
  return {
    id: 'asset-1',
    release_id: 'release-1',
    platform: 'windows',
    asset_role: 'installer',
    delivery_type: 'uploaded_file',
    is_primary: true,
    is_public: true,
    label: 'Installer',
    original_file_name: 'SoulSetup.exe',
    storage_backend: 'local',
    external_url: null,
    content_type: 'application/octet-stream',
    file_size_bytes: 1024,
    file_sha256: 'sha256',
    sort_order: 0,
    note: null,
    download_url: '/api/v1/public/client-release-assets/asset-1/download',
    created_at: '2026-03-16T00:00:00Z',
    updated_at: '2026-03-16T00:00:00Z',
    ...overrides,
  }
}

function createRelease(assets: ClientReleaseAssetResponse[]): ClientReleaseResponse {
  return {
    id: 'release-1',
    product: 'desktop',
    version: '1.0.0',
    build_number: 101,
    channel: 'stable',
    status: 'draft',
    title: 'Soul Desktop',
    release_notes_markdown: '',
    upgrade_notes_markdown: '',
    force_update: false,
    published_at: null,
    created_by: null,
    created_by_name: null,
    updated_by: null,
    updated_by_name: null,
    asset_count: assets.length,
    assets,
    created_at: '2026-03-16T00:00:00Z',
    updated_at: '2026-03-16T00:00:00Z',
  }
}

describe('clientReleasePlatforms', () => {
  it('marks missing desktop platforms and recommends macOS when Windows is already ready', () => {
    const release = createRelease([
      createAsset({
        platform: 'windows',
        label: 'Windows Installer',
        original_file_name: 'SoulSetup.exe',
      }),
    ])

    const slots = buildReleasePlatformSlots(release)
    expect(slots).toEqual([
      expect.objectContaining({ platform: 'windows', status: 'ready', assetCount: 1 }),
      expect.objectContaining({ platform: 'macos', status: 'missing', assetCount: 0 }),
    ])
    expect(resolvePreferredPlatformForNewAsset(release)).toBe('macos')
  })

  it('treats a macOS public primary installer as ready for public download', () => {
    const release = createRelease([
      createAsset({
        id: 'asset-macos',
        platform: 'macos',
        label: 'macOS DMG',
        original_file_name: 'SoulDesktop-arm64.dmg',
        download_url: '/api/v1/public/client-release-assets/asset-macos/download',
      }),
    ])

    const macosSlot = buildReleasePlatformSlots(release).find((slot) => slot.platform === 'macos')
    expect(macosSlot).toEqual(
      expect.objectContaining({
        platform: 'macos',
        status: 'ready',
        assetCount: 1,
        hasPrimaryAsset: true,
        hasPublicPrimaryAsset: true,
      }),
    )
  })
})
