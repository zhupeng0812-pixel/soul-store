import type {
  ClientReleaseAssetResponse,
  ClientReleaseAssetRole,
  ClientReleasePlatform,
  ClientReleaseProduct,
  ClientReleaseResponse,
} from '../types'

export type ReleasePlatformSlotStatus = 'ready' | 'pending' | 'missing'

export interface ReleasePlatformBlueprint {
  platform: ClientReleasePlatform
  label: string
  helper: string
  defaultAssetRole: ClientReleaseAssetRole
}

export interface ReleasePlatformSlot extends ReleasePlatformBlueprint {
  status: ReleasePlatformSlotStatus
  assetCount: number
  hasPrimaryAsset: boolean
  hasPublicPrimaryAsset: boolean
}

export const RELEASE_PLATFORM_STATUS_LABELS: Record<ReleasePlatformSlotStatus, string> = {
  ready: '公开就绪',
  pending: '待补充',
  missing: '未配置',
}

export const RELEASE_PLATFORM_STATUS_TYPES: Record<ReleasePlatformSlotStatus, 'success' | 'warning' | 'default'> = {
  ready: 'success',
  pending: 'warning',
  missing: 'default',
}

const DESKTOP_PLATFORM_BLUEPRINTS: ReleasePlatformBlueprint[] = [
  {
    platform: 'windows',
    label: 'Windows',
    helper: '安装包、Blockmap、YAML 清单',
    defaultAssetRole: 'installer',
  },
  {
    platform: 'macos',
    label: 'macOS',
    helper: 'DMG、PKG、ZIP、PLIST 清单',
    defaultAssetRole: 'installer',
  },
]

const MOBILE_PLATFORM_BLUEPRINTS: ReleasePlatformBlueprint[] = [
  {
    platform: 'android',
    label: 'Android',
    helper: 'APK、AAB 或商店分发',
    defaultAssetRole: 'package',
  },
  {
    platform: 'ios',
    label: 'iOS',
    helper: 'IPA、PLIST 或商店链接',
    defaultAssetRole: 'package',
  },
]

function hasDeliverableSource(asset: ClientReleaseAssetResponse) {
  if (asset.delivery_type === 'external_url') {
    return Boolean(asset.external_url)
  }
  return Boolean(asset.original_file_name || asset.file_size_bytes != null)
}

export function getReleasePlatformBlueprints(product: ClientReleaseProduct): ReleasePlatformBlueprint[] {
  return product === 'desktop' ? DESKTOP_PLATFORM_BLUEPRINTS : MOBILE_PLATFORM_BLUEPRINTS
}

export function buildReleasePlatformSlots(
  release: Pick<ClientReleaseResponse, 'product' | 'assets'>,
): ReleasePlatformSlot[] {
  return getReleasePlatformBlueprints(release.product).map((blueprint) => {
    const platformAssets = release.assets.filter((asset) => asset.platform === blueprint.platform)
    const hasPrimaryAsset = platformAssets.some((asset) => asset.is_primary)
    const hasPublicPrimaryAsset = platformAssets.some(
      (asset) => asset.is_primary && asset.is_public && hasDeliverableSource(asset),
    )

    return {
      ...blueprint,
      assetCount: platformAssets.length,
      hasPrimaryAsset,
      hasPublicPrimaryAsset,
      status: hasPublicPrimaryAsset ? 'ready' : platformAssets.length > 0 ? 'pending' : 'missing',
    }
  })
}

export function resolvePreferredPlatformForNewAsset(
  release: Pick<ClientReleaseResponse, 'product' | 'assets'>,
): ClientReleasePlatform {
  const slots = buildReleasePlatformSlots(release)
  return slots.find((slot) => slot.status !== 'ready')?.platform
    ?? slots[0]?.platform
    ?? (release.product === 'desktop' ? 'windows' : 'android')
}
