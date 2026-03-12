<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  NButton,
  NEmpty,
  NInput,
  NModal,
  NSelect,
  NSpin,
  NSwitch,
  NTag,
  useMessage,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import type {
  DesktopCloudSession,
  DesktopRemoteInstanceSkill,
  DesktopRemoteInstanceSkillCatalogItem,
  DesktopRemoteSkillCatalogItem,
  DesktopRemoteSkillReleaseSummary,
  DesktopRemoteWorkspaceSummary,
} from '../types'

type SkillsCenterView = 'catalog' | 'installed' | 'local' | 'external'

interface CatalogEntry {
  skill: DesktopRemoteSkillCatalogItem
  latestApprovedRelease?: DesktopRemoteSkillReleaseSummary | null
  compatible: boolean | null
  missingBins: string[]
  missingEnv: string[]
  osMismatch: boolean
}

interface DiscoveredInstalledSkill {
  slug: string
  path: string
  sourceRoot: string
  updatedAt: string
}

interface AutoSyncRetryState {
  failCount: number
  nextRetryAt: number
  lastError: string
}

interface TargetSkillsSnapshot {
  catalog: DesktopRemoteInstanceSkillCatalogItem[]
  installed: DesktopRemoteInstanceSkill[]
  discovered: DiscoveredInstalledSkill[]
}

interface InstalledSkillEntry {
  key: string
  kind: 'remote' | 'discovered'
  skillId: string
  slug: string
  displayName: string
  description: string
  category: string
  enabled: boolean
  installState?: string
  runtimeStatus?: string | null
  release?: DesktopRemoteSkillReleaseSummary | null
  installedAt: string
  lastSyncedAt?: string | null
  lastError?: string | null
  sourcePaths: string[]
  remoteItem?: DesktopRemoteInstanceSkill
  skill?: DesktopRemoteSkillCatalogItem | null
  discoveryHint?: string | null
}

const installedSkillDiscoveryFallbackRoots = ['/home/node/.openclaw/workspace/skills']
const installedSkillPollIntervalMs = 60_000
const autoSyncManagedSkillRoot = '/app/skills'
const autoSyncBackoffScheduleMs = [60_000, 5 * 60_000, 15 * 60_000, 60 * 60_000]
const autoSyncSuppressAfterUninstallMs = 10 * 60_000

const router = useRouter()
const message = useMessage()

const categoryLabel: Record<string, string> = {
  tool: '工具',
  strategy: '策略',
  integration: '集成',
  workflow: '工作流',
}

const categoryEmoji: Record<string, string> = {
  tool: '🛠',
  strategy: '🧠',
  integration: '🔌',
  workflow: '🧭',
}

const sourceLabel: Record<string, string> = {
  upload_bundle: '上传',
  builtin: '内置',
  git_import: 'Git',
  clawhub_import: 'ClawHub',
}

const visibilityLabel: Record<string, string> = {
  private: '私有',
  org: '组织',
  public: '公开',
}

const runtimeLabel: Record<string, string> = {
  pending: '待同步',
  synced: '已同步',
  failed: '失败',
  disabled: '已停用',
}

const runtimeTagType: Record<string, 'default' | 'info' | 'success' | 'warning' | 'error'> = {
  pending: 'info',
  synced: 'success',
  failed: 'error',
  disabled: 'default',
}

const viewOptions: Array<{ key: SkillsCenterView; label: string; description: string }> = [
  { key: 'catalog', label: 'Catalog', description: '云端目录与实例兼容性' },
  { key: 'installed', label: 'Installed', description: '当前远程实例已安装技能' },
  { key: 'local', label: 'Local', description: '本地目录发现，后续接线' },
  { key: 'external', label: 'External', description: '导入来源与审核入口，后续接线' },
]

const categoryOptions = [
  { label: '全部分类', value: '' },
  { label: '工具', value: 'tool' },
  { label: '策略', value: 'strategy' },
  { label: '集成', value: 'integration' },
  { label: '工作流', value: 'workflow' },
]

const targetStorageKey = 'soul-desktop.skills.selected-instance-id'

const loading = ref(true)
const targetLoading = ref(false)
const ready = ref(false)
const session = ref<DesktopCloudSession | null>(null)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const genericCatalog = ref<DesktopRemoteSkillCatalogItem[]>([])
const instanceCatalog = ref<DesktopRemoteInstanceSkillCatalogItem[]>([])
const installedSkills = ref<DesktopRemoteInstanceSkill[]>([])
const discoveredInstalledSkills = ref<DiscoveredInstalledSkill[]>([])
const activeView = ref<SkillsCenterView>('catalog')
const selectedInstanceId = ref('')
const searchQuery = ref('')
const selectedCategory = ref('')
const installingSkillId = ref<string | null>(null)
const togglingSkillId = ref<string | null>(null)
const savingConfigSkillId = ref<string | null>(null)
const uninstallingSkill = ref<DesktopRemoteInstanceSkill | null>(null)
const editingSkill = ref<DesktopRemoteInstanceSkill | null>(null)
const editingConfig = ref('{}')
const autoSyncingSkillKeys = ref<string[]>([])
const autoSyncRetryStates = ref<Record<string, AutoSyncRetryState>>({})
const autoSyncSuppressedUntil = ref<Record<string, number>>({})

const isLoggedIn = computed(() => Boolean(session.value?.loggedIn))
const visibleViewOptions = viewOptions.filter(
  (view) => view.key === 'catalog' || view.key === 'installed',
)
const autoSyncReconcilingInstanceIds = new Set<string>()

function normalizeInstanceId(value: string | null | undefined) {
  return String(value || '')
    .trim()
    .replace(/^urn:uuid:/i, '')
    .replace(/^\$+/, '')
}

function normalizeSkillPath(value: string | null | undefined) {
  return String(value || '').trim().replace(/\/+$/, '')
}

function buildAutoSyncStateKey(instanceId: string, slug: string) {
  return `${normalizeInstanceId(instanceId)}|${String(slug || '').trim()}`
}

function parseAutoSyncStateKey(key: string) {
  const separatorIndex = String(key).indexOf('|')
  if (separatorIndex < 0) {
    return {
      instanceId: '',
      slug: '',
    }
  }
  return {
    instanceId: key.slice(0, separatorIndex),
    slug: key.slice(separatorIndex + 1),
  }
}

function isManagedDiscoveredSkillPath(path: string) {
  const normalizedPath = normalizeSkillPath(path)
  return (
    normalizedPath === autoSyncManagedSkillRoot ||
    normalizedPath.startsWith(`${autoSyncManagedSkillRoot}/`)
  )
}

function updateAutoSyncingSkillKey(key: string, active: boolean) {
  const next = new Set(autoSyncingSkillKeys.value)
  if (active) {
    next.add(key)
  } else {
    next.delete(key)
  }
  autoSyncingSkillKeys.value = [...next]
}

function setAutoSyncRetryState(key: string, state: AutoSyncRetryState | null) {
  const next = { ...autoSyncRetryStates.value }
  if (state) {
    next[key] = state
  } else {
    delete next[key]
  }
  autoSyncRetryStates.value = next
}

function setAutoSyncSuppressedUntil(key: string, timestamp: number | null) {
  const next = { ...autoSyncSuppressedUntil.value }
  if (timestamp && timestamp > Date.now()) {
    next[key] = timestamp
  } else {
    delete next[key]
  }
  autoSyncSuppressedUntil.value = next
}

function getAutoSyncRetryDelayMs(failCount: number) {
  const index = Math.min(Math.max(failCount - 1, 0), autoSyncBackoffScheduleMs.length - 1)
  return autoSyncBackoffScheduleMs[index] ?? autoSyncBackoffScheduleMs[autoSyncBackoffScheduleMs.length - 1] ?? 60_000
}

const workspaceOptions = computed(() =>
  remoteWorkspaces.value
    .filter((summary) => normalizeInstanceId(summary.workspace.remoteInstanceId))
    .map((summary) => ({
      label: summary.workspace.name,
      value: normalizeInstanceId(summary.workspace.remoteInstanceId),
    })),
)

const selectedWorkspaceSummary = computed(() => {
  const selected = normalizeInstanceId(selectedInstanceId.value)
  return (
    remoteWorkspaces.value.find(
      (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === selected,
    ) || null
  )
})

const catalogEntries = computed<CatalogEntry[]>(() => {
  if (selectedWorkspaceSummary.value) {
    return instanceCatalog.value.map((item) => ({
      skill: item.skill,
      latestApprovedRelease: item.latestApprovedRelease ?? null,
      compatible: item.compatible,
      missingBins: item.missingBins,
      missingEnv: item.missingEnv,
      osMismatch: item.osMismatch,
    }))
  }
  return genericCatalog.value.map((skill) => ({
    skill,
    latestApprovedRelease: skill.latestApprovedReleaseId
      ? {
          id: skill.latestApprovedReleaseId,
          version: skill.latestApprovedVersion ?? skill.version,
          releaseStatus: skill.latestReleaseStatus ?? skill.status,
        }
      : null,
    compatible: null,
    missingBins: [],
    missingEnv: [],
    osMismatch: false,
  }))
})

const installedBySkillId = computed(() => {
  const mapping = new Map<string, DesktopRemoteInstanceSkill>()
  installedSkills.value.forEach((item) => {
    mapping.set(item.skillId, item)
  })
  return mapping
})

const catalogSkillById = computed(() => {
  const mapping = new Map<string, DesktopRemoteSkillCatalogItem>()
  genericCatalog.value.forEach((skill) => {
    mapping.set(skill.id, skill)
  })
  instanceCatalog.value.forEach((item) => {
    mapping.set(item.skill.id, item.skill)
  })
  return mapping
})

const instanceCatalogBySkillId = computed(() => {
  const mapping = new Map<string, DesktopRemoteInstanceSkillCatalogItem>()
  instanceCatalog.value.forEach((item) => {
    mapping.set(item.skill.id, item)
  })
  return mapping
})

const catalogSkillBySlug = computed(() => {
  const mapping = new Map<string, DesktopRemoteSkillCatalogItem>()
  catalogSkillById.value.forEach((skill) => {
    if (skill.slug) {
      mapping.set(skill.slug, skill)
    }
  })
  return mapping
})

const discoveredSkillPathsBySlug = computed(() => {
  const mapping = new Map<string, string[]>()
  discoveredInstalledSkills.value.forEach((item) => {
    const current = mapping.get(item.slug) || []
    current.push(item.path)
    mapping.set(item.slug, current)
  })
  return mapping
})

function resolveDiscoveredEntryState(
  instanceId: string,
  slug: string,
  skill: DesktopRemoteSkillCatalogItem | null,
  sourcePaths: string[],
) {
  const stateKey = buildAutoSyncStateKey(instanceId, slug)
  const retryState = autoSyncRetryStates.value[stateKey] || null
  const suppressedUntil = autoSyncSuppressedUntil.value[stateKey] || 0
  const syncing = autoSyncingSkillKeys.value.includes(stateKey)
  const managedSource = sourcePaths.some((path) => isManagedDiscoveredSkillPath(path))
  const catalogEntry = skill ? instanceCatalogBySkillId.value.get(skill.id) || null : null

  if (syncing) {
    return {
      installState: '补录中',
      lastError: null,
      discoveryHint: '正在根据 /app/skills 中的托管目录补录平台安装记录。',
    }
  }

  if (suppressedUntil > Date.now()) {
    return {
      installState: '已暂停补录',
      lastError: null,
      discoveryHint: '该技能刚被卸载，暂时不会根据本地目录自动补录。',
    }
  }

  if (!managedSource) {
    return {
      installState: '目录发现',
      lastError: null,
      discoveryHint: '仅自动补录 /app/skills 下的平台托管技能目录；其他目录仍需手动通过平台安装。',
    }
  }

  if (!skill || !catalogEntry?.latestApprovedRelease) {
    return {
      installState: '目录发现',
      lastError: null,
      discoveryHint: '已在 /app/skills 发现该技能，但平台目录里还没有可自动补录的 approved release。',
    }
  }

  if (catalogEntry.compatible !== true) {
    return {
      installState: '待补依赖',
      lastError: retryState?.lastError || null,
      discoveryHint: '平台已识别该技能，但当前实例依赖未满足，暂不会自动补录。',
    }
  }

  if (retryState && retryState.nextRetryAt > Date.now()) {
    return {
      installState: '等待重试',
      lastError: retryState.lastError,
      discoveryHint: '自动补录失败，已进入退避等待，后续轮询会自动重试。',
    }
  }

  return {
    installState: '待补录',
    lastError: retryState?.lastError || null,
    discoveryHint: '已在 /app/skills 发现该技能，技能中心会自动补录平台安装记录。',
  }
}

const installedSkillEntries = computed<InstalledSkillEntry[]>(() => {
  const entries: InstalledSkillEntry[] = []
  const remoteSlugs = new Set<string>()

  installedSkills.value.forEach((item) => {
    const resolvedSkill = item.skill ?? catalogSkillById.value.get(item.skillId) ?? null
    const slug = resolvedSkill?.slug || ''
    if (slug) {
      remoteSlugs.add(slug)
    }
    entries.push({
      key: item.id,
      kind: 'remote',
      skillId: item.skillId,
      slug,
      displayName: resolvedSkill?.displayName ?? item.skillId,
      description: resolvedSkill?.description || '暂无描述',
      category: resolvedSkill?.category || '',
      enabled: item.enabled,
      installState: item.installState,
      runtimeStatus: item.runtimeStatus,
      release: item.release ?? null,
      installedAt: item.installedAt,
      lastSyncedAt: item.lastSyncedAt,
      lastError: item.lastError,
      sourcePaths: slug ? discoveredSkillPathsBySlug.value.get(slug) || [] : [],
      remoteItem: item,
      skill: resolvedSkill,
    })
  })

  discoveredSkillPathsBySlug.value.forEach((paths, slug) => {
    if (remoteSlugs.has(slug)) return
    const matchedSkill = catalogSkillBySlug.value.get(slug) ?? null
    const latestUpdatedAt = discoveredInstalledSkills.value
      .filter((item) => item.slug === slug)
      .map((item) => item.updatedAt)
      .sort()
      .pop() || ''
    const nextState = resolveDiscoveredEntryState(
      selectedInstanceId.value,
      slug,
      matchedSkill,
      paths,
    )

    entries.push({
      key: `discovered:${slug}`,
      kind: 'discovered',
      skillId: matchedSkill?.id ?? slug,
      slug,
      displayName: matchedSkill?.displayName ?? slug,
      description: matchedSkill?.description || '已从实例目录发现，但云端还没有返回对应的安装记录。',
      category: matchedSkill?.category || '',
      enabled: false,
      installState: nextState.installState,
      runtimeStatus: null,
      release: null,
      installedAt: latestUpdatedAt,
      lastSyncedAt: null,
      lastError: nextState.lastError,
      sourcePaths: paths,
      skill: matchedSkill,
      discoveryHint: nextState.discoveryHint,
    })
  })

  return entries.sort((left, right) => {
    if (left.kind !== right.kind) return left.kind === 'remote' ? -1 : 1
    return String(right.installedAt || '').localeCompare(String(left.installedAt || ''))
  })
})

const filteredCatalogEntries = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  return catalogEntries.value.filter((entry) => {
    const matchesCategory = !selectedCategory.value || entry.skill.category === selectedCategory.value
    if (!matchesCategory) return false
    if (!query) return true
    const haystack = [
      entry.skill.displayName,
      entry.skill.slug,
      entry.skill.description || '',
      ...entry.skill.tags,
    ]
      .join(' ')
      .toLowerCase()
    return haystack.includes(query)
  })
})

const filteredInstalledEntries = computed(() => {
  const query = searchQuery.value.trim().toLowerCase()
  return installedSkillEntries.value.filter((item) => {
    const category = item.category || ''
    if (selectedCategory.value && category !== selectedCategory.value) return false
    if (!query) return true
    const haystack = [
      item.displayName,
      item.slug,
      item.skillId,
      item.description,
      ...item.sourcePaths,
    ]
      .join(' ')
      .toLowerCase()
    return haystack.includes(query)
  })
})

const compatibleCatalogCount = computed(() =>
  catalogEntries.value.filter((entry) => entry.compatible !== false).length,
)

const blockedCatalogCount = computed(() =>
  catalogEntries.value.filter((entry) => entry.compatible === false).length,
)

const installedSkillCount = computed(() => installedSkillEntries.value.length)

const enabledInstalledCount = computed(() =>
  installedSkillEntries.value.filter((item) => item.kind === 'remote' && item.enabled).length,
)

const catalogEmptyDescription = computed(() => {
  if (!isLoggedIn.value) return '先登录云端账号以查看技能目录'
  if (!filteredCatalogEntries.value.length && (searchQuery.value || selectedCategory.value)) {
    return '没有匹配当前筛选条件的技能'
  }
  if (!selectedWorkspaceSummary.value) {
    return '请选择一个远程实例以查看兼容结果'
  }
  return '当前目录里还没有可展示的技能'
})

const installedEmptyDescription = computed(() => {
  if (!selectedWorkspaceSummary.value) return '请选择一个远程实例查看已安装技能'
  if (!filteredInstalledEntries.value.length && (searchQuery.value || selectedCategory.value)) {
    return '没有匹配当前筛选条件的已安装技能'
  }
  return '当前实例还没有安装任何技能'
})

const currentViewHeading = computed(() => {
  if (activeView.value === 'installed') return '已安装'
  if (activeView.value === 'local') return '本地发现'
  if (activeView.value === 'external') return '外部来源'
  return '技能目录'
})

const currentViewDescription = computed(() => {
  if (activeView.value === 'installed') return '查看当前远程实例已安装技能，并管理配置、启停和卸载。'
  if (activeView.value === 'local') return '预留本地 user/workspace scope 技能接入视图。'
  if (activeView.value === 'external') return '预留外部导入与审核入口，后续再接审批链路。'
  return '浏览云端技能目录，按当前实例兼容性直接安装或升级。'
})

const currentViewCount = computed(() => {
  if (activeView.value === 'installed') return filteredInstalledEntries.value.length
  if (activeView.value === 'catalog') return filteredCatalogEntries.value.length
  return 0
})

let installedSkillPollTimer: ReturnType<typeof window.setInterval> | null = null

function readStoredTargetId() {
  try {
    return normalizeInstanceId(window.localStorage.getItem(targetStorageKey))
  } catch {
    return ''
  }
}

function writeStoredTargetId(value: string) {
  try {
    if (!value) {
      window.localStorage.removeItem(targetStorageKey)
      return
    }
    window.localStorage.setItem(targetStorageKey, value)
  } catch {
    // Ignore localStorage failures.
  }
}

function resolvePreferredTargetId(items: DesktopRemoteWorkspaceSummary[]) {
  const stored = readStoredTargetId()
  const options = items.filter((summary) => normalizeInstanceId(summary.workspace.remoteInstanceId))
  if (stored) {
    const matched = options.find(
      (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === stored,
    )
    if (matched) return normalizeInstanceId(matched.workspace.remoteInstanceId)
  }
  const primary = options.find((summary) => summary.workspace.primary)
  if (primary) return normalizeInstanceId(primary.workspace.remoteInstanceId)
  return normalizeInstanceId(options[0]?.workspace.remoteInstanceId)
}

function formatDateTime(value: string | null | undefined) {
  if (!value) return '未知'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN')
}

function getSkillStatusLabel(skill: DesktopRemoteSkillCatalogItem) {
  if (skill.latestApprovedVersion) return `已上架 v${skill.latestApprovedVersion}`
  if (skill.latestReleaseStatus) return `最新 Release ${skill.latestReleaseStatus}`
  return `状态 ${skill.status}`
}

function getCatalogAction(entry: CatalogEntry) {
  const installed = installedBySkillId.value.get(entry.skill.id)
  if (!selectedWorkspaceSummary.value) {
    return {
      label: '选择实例后安装',
      disabled: true,
      loading: false,
      secondary: true,
    }
  }
  if (!entry.latestApprovedRelease) {
    return {
      label: '无可安装 Release',
      disabled: true,
      loading: false,
      secondary: true,
    }
  }
  if (entry.compatible === false) {
    return {
      label: '依赖未满足',
      disabled: true,
      loading: false,
      secondary: true,
    }
  }
  if (installingSkillId.value === entry.skill.id) {
    return {
      label: '安装中',
      disabled: true,
      loading: true,
      secondary: false,
    }
  }
  if (!installed) {
    return {
      label: '安装',
      disabled: false,
      loading: false,
      secondary: false,
    }
  }
  if (entry.latestApprovedRelease.id && installed.releaseId !== entry.latestApprovedRelease.id) {
    return {
      label: '升级',
      disabled: false,
      loading: false,
      secondary: false,
    }
  }
  return {
    label: '已安装',
    disabled: true,
    loading: false,
    secondary: true,
  }
}

function pruneAutoSyncState(instanceId: string, snapshot: TargetSkillsSnapshot) {
  const normalizedInstanceId = normalizeInstanceId(instanceId)
  if (!normalizedInstanceId) return

  const activeDiscoveredSlugs = new Set(snapshot.discovered.map((item) => item.slug))
  const installedSlugs = new Set<string>()
  snapshot.installed.forEach((item) => {
    const slug =
      item.skill?.slug ||
      snapshot.catalog.find((catalogItem) => catalogItem.skill.id === item.skillId)?.skill.slug ||
      ''
    if (slug) {
      installedSlugs.add(slug)
    }
  })

  Object.keys(autoSyncRetryStates.value).forEach((key) => {
    const parsed = parseAutoSyncStateKey(key)
    if (parsed.instanceId !== normalizedInstanceId) return
    if (!activeDiscoveredSlugs.has(parsed.slug) || installedSlugs.has(parsed.slug)) {
      setAutoSyncRetryState(key, null)
    }
  })

  Object.keys(autoSyncSuppressedUntil.value).forEach((key) => {
    const parsed = parseAutoSyncStateKey(key)
    if (parsed.instanceId !== normalizedInstanceId) return
    if (!activeDiscoveredSlugs.has(parsed.slug) || installedSlugs.has(parsed.slug)) {
      setAutoSyncSuppressedUntil(key, null)
    }
  })
}

function buildAutoSyncCandidates(instanceId: string, snapshot: TargetSkillsSnapshot) {
  const normalizedInstanceId = normalizeInstanceId(instanceId)
  if (!normalizedInstanceId) return []

  const catalogMatchesBySlug = new Map<string, DesktopRemoteInstanceSkillCatalogItem[]>()
  snapshot.catalog.forEach((item) => {
    const slug = String(item.skill.slug || '').trim()
    if (!slug) return
    const current = catalogMatchesBySlug.get(slug) || []
    current.push(item)
    catalogMatchesBySlug.set(slug, current)
  })

  const installedSkillIds = new Set(snapshot.installed.map((item) => item.skillId))
  const discoveredBySlug = new Map<string, DiscoveredInstalledSkill[]>()
  snapshot.discovered.forEach((item) => {
    const slug = String(item.slug || '').trim()
    if (!slug) return
    const current = discoveredBySlug.get(slug) || []
    current.push(item)
    discoveredBySlug.set(slug, current)
  })

  const candidates: Array<{
    stateKey: string
    slug: string
    skillId: string
    releaseId: string
  }> = []

  discoveredBySlug.forEach((items, slug) => {
    const stateKey = buildAutoSyncStateKey(normalizedInstanceId, slug)
    if (autoSyncingSkillKeys.value.includes(stateKey)) return

    const suppressedUntil = autoSyncSuppressedUntil.value[stateKey] || 0
    if (suppressedUntil > Date.now()) return

    const retryState = autoSyncRetryStates.value[stateKey]
    if (retryState && retryState.nextRetryAt > Date.now()) return

    const managedItems = items.filter((item) => isManagedDiscoveredSkillPath(item.path))
    if (!managedItems.length) return

    const matches = catalogMatchesBySlug.get(slug) || []
    if (matches.length !== 1) return

    const matched = matches[0]
    if (!matched) return
    if (installingSkillId.value === matched.skill.id) return
    if (installedSkillIds.has(matched.skill.id)) return
    if (matched.compatible !== true || !matched.latestApprovedRelease?.id) return

    candidates.push({
      stateKey,
      slug,
      skillId: matched.skill.id,
      releaseId: matched.latestApprovedRelease.id,
    })
  })

  return candidates
}

async function reconcileDiscoveredInstalledSkills(
  instanceId: string,
  snapshot: TargetSkillsSnapshot,
) {
  const normalizedInstanceId = normalizeInstanceId(instanceId)
  if (!normalizedInstanceId || !isLoggedIn.value) return
  if (autoSyncReconcilingInstanceIds.has(normalizedInstanceId)) return

  pruneAutoSyncState(normalizedInstanceId, snapshot)
  const candidates = buildAutoSyncCandidates(normalizedInstanceId, snapshot)
  if (!candidates.length) return

  autoSyncReconcilingInstanceIds.add(normalizedInstanceId)
  let syncedAny = false
  try {
    for (const candidate of candidates) {
      if (normalizeInstanceId(selectedInstanceId.value) !== normalizedInstanceId) {
        return
      }

      updateAutoSyncingSkillKey(candidate.stateKey, true)
      try {
        await desktopApi.cloud.installSkill(normalizedInstanceId, {
          skillId: candidate.skillId,
          releaseId: candidate.releaseId,
        })
        setAutoSyncRetryState(candidate.stateKey, null)
        setAutoSyncSuppressedUntil(candidate.stateKey, null)
        syncedAny = true
      } catch (error) {
        const previous = autoSyncRetryStates.value[candidate.stateKey]
        const nextFailCount = (previous?.failCount || 0) + 1
        setAutoSyncRetryState(candidate.stateKey, {
          failCount: nextFailCount,
          nextRetryAt: Date.now() + getAutoSyncRetryDelayMs(nextFailCount),
          lastError: error instanceof Error ? error.message : '自动补录安装记录失败',
        })
      } finally {
        updateAutoSyncingSkillKey(candidate.stateKey, false)
      }
    }
  } finally {
    autoSyncReconcilingInstanceIds.delete(normalizedInstanceId)
  }

  if (syncedAny && normalizeInstanceId(selectedInstanceId.value) === normalizedInstanceId) {
    await loadTargetSkills(normalizedInstanceId, { silent: true })
  }
}

async function loadCatalog() {
  genericCatalog.value = await desktopApi.cloud.listSkills()
}

async function discoverInstalledSkills(instanceId: string) {
  const normalizedInstanceId = normalizeInstanceId(instanceId)
  if (!normalizedInstanceId) return []

  const candidateRoots = new Set<string>(['skills', 'workspace/skills'])
  try {
    const rootEntries = await desktopApi.cloud.listFiles(normalizedInstanceId)
    rootEntries
      .filter((entry) => entry.isDir)
      .forEach((entry) => {
        const path = String(entry.relativePath || '').replace(/\/+$/, '')
        if (!path) return
        if (entry.name === 'skills') {
          candidateRoots.add(path)
        }
        if (entry.name === 'workspace') {
          candidateRoots.add(`${path}/skills`)
        }
      })
  } catch {
    // Ignore root listing failures and fall back to known skill paths.
  }
  installedSkillDiscoveryFallbackRoots.forEach((root) => candidateRoots.add(root))

  const discoveredGroups = await Promise.all(
    [...candidateRoots].map(async (root) => {
      try {
        const entries = await desktopApi.cloud.listFiles(normalizedInstanceId, root)
        return entries
          .filter((entry) => entry.isDir)
          .map((entry) => ({
            slug: entry.name,
            path: entry.relativePath || `${root.replace(/\/+$/, '')}/${entry.name}`,
            sourceRoot: root,
            updatedAt: entry.updatedAt,
          }))
      } catch {
        return []
      }
    }),
  )
  let managedSkillGroup: DiscoveredInstalledSkill[] = []
  try {
    const appSkills = await desktopApi.cloud.listAppSkills(normalizedInstanceId)
    managedSkillGroup = appSkills.entries.map((entry) => ({
      slug: entry.slug,
      path: entry.path,
      sourceRoot: appSkills.root || autoSyncManagedSkillRoot,
      updatedAt: entry.updatedAt || '',
    }))
  } catch {
    managedSkillGroup = []
  }

  const deduped = new Map<string, DiscoveredInstalledSkill>()
  ;[...discoveredGroups.flat(), ...managedSkillGroup].forEach((item) => {
    deduped.set(`${item.slug}:${item.path}`, item)
  })
  return [...deduped.values()]
}

async function loadTargetSkills(instanceId: string, options: { silent?: boolean } = {}) {
  const normalized = normalizeInstanceId(instanceId)
  if (!normalized) {
    instanceCatalog.value = []
    installedSkills.value = []
    discoveredInstalledSkills.value = []
    return
  }
  if (!options.silent) {
    targetLoading.value = true
  }
  try {
    const [catalog, installed, discovered] = await Promise.all([
      desktopApi.cloud.listInstanceSkillCatalog(normalized),
      desktopApi.cloud.listInstanceSkills(normalized),
      discoverInstalledSkills(normalized),
    ])
    if (normalizeInstanceId(selectedInstanceId.value) !== normalized) return
    instanceCatalog.value = catalog
    installedSkills.value = installed
    discoveredInstalledSkills.value = discovered
    await reconcileDiscoveredInstalledSkills(normalized, {
      catalog,
      installed,
      discovered,
    })
  } finally {
    if (!options.silent) {
      targetLoading.value = false
    }
  }
}

async function load() {
  loading.value = true
  ready.value = false
  try {
    const nextSession = await desktopApi.cloud.getSession().catch(() => ({
      loggedIn: false,
      serverUrl: '',
      status: 'disconnected' as const,
      user: null,
    }))
    session.value = nextSession

    if (!nextSession.loggedIn) {
      remoteWorkspaces.value = []
      genericCatalog.value = []
      instanceCatalog.value = []
      installedSkills.value = []
      discoveredInstalledSkills.value = []
      selectedInstanceId.value = ''
      autoSyncingSkillKeys.value = []
      autoSyncRetryStates.value = {}
      autoSyncSuppressedUntil.value = {}
      return
    }

    const [workspaces] = await Promise.all([
      desktopApi.cloud.listRemoteWorkspaces(),
      loadCatalog(),
    ])
    remoteWorkspaces.value = workspaces

    const nextTargetId = resolvePreferredTargetId(workspaces)
    selectedInstanceId.value = nextTargetId
    if (nextTargetId) {
      await loadTargetSkills(nextTargetId)
    } else {
      instanceCatalog.value = []
      installedSkills.value = []
      discoveredInstalledSkills.value = []
    }
  } catch (error) {
    message.error(error instanceof Error ? error.message : '加载技能中心失败')
  } finally {
    ready.value = true
    loading.value = false
  }
}

async function refreshSkills() {
  if (!isLoggedIn.value) {
    await load()
    return
  }
  loading.value = true
  try {
    await loadCatalog()
    if (selectedWorkspaceSummary.value) {
      await loadTargetSkills(selectedInstanceId.value)
    }
  } catch (error) {
    message.error(error instanceof Error ? error.message : '刷新技能数据失败')
  } finally {
    loading.value = false
  }
}

async function refreshInstalledDiscovery() {
  if (!selectedWorkspaceSummary.value) return
  try {
    await loadTargetSkills(selectedInstanceId.value)
    message.success('已刷新实例目录中的技能发现结果')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '刷新安装发现失败')
  }
}

function stopInstalledSkillPolling() {
  if (installedSkillPollTimer !== null) {
    window.clearInterval(installedSkillPollTimer)
    installedSkillPollTimer = null
  }
}

function startInstalledSkillPolling() {
  stopInstalledSkillPolling()
  const normalizedInstanceId = normalizeInstanceId(selectedInstanceId.value)
  if (!isLoggedIn.value || !normalizedInstanceId) return
  installedSkillPollTimer = window.setInterval(() => {
    if (loading.value || targetLoading.value) return
    void loadTargetSkills(normalizedInstanceId).catch(() => {})
  }, installedSkillPollIntervalMs)
}

async function handleInstall(entry: CatalogEntry) {
  if (!selectedWorkspaceSummary.value || !entry.latestApprovedRelease) return
  installingSkillId.value = entry.skill.id
  try {
    const alreadyInstalled = installedBySkillId.value.has(entry.skill.id)
    await desktopApi.cloud.installSkill(selectedInstanceId.value, {
      skillId: entry.skill.id,
      releaseId: entry.latestApprovedRelease.id,
    })
    const stateKey = buildAutoSyncStateKey(selectedInstanceId.value, entry.skill.slug)
    setAutoSyncRetryState(stateKey, null)
    setAutoSyncSuppressedUntil(stateKey, null)
    await loadTargetSkills(selectedInstanceId.value)
    message.success(alreadyInstalled ? '技能已升级' : '技能已安装')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '安装技能失败')
  } finally {
    installingSkillId.value = null
  }
}

async function handleToggleEnabled(item: DesktopRemoteInstanceSkill) {
  togglingSkillId.value = item.id
  try {
    await desktopApi.cloud.updateInstanceSkill(selectedInstanceId.value, item.skillId, {
      enabled: !item.enabled,
    })
    await loadTargetSkills(selectedInstanceId.value)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '更新技能状态失败')
  } finally {
    togglingSkillId.value = null
  }
}

function openConfigModal(item: DesktopRemoteInstanceSkill) {
  editingSkill.value = item
  editingConfig.value = JSON.stringify(item.config || {}, null, 2)
}

async function saveConfig() {
  if (!editingSkill.value) return
  let nextConfig: Record<string, unknown>
  try {
    nextConfig = JSON.parse(editingConfig.value || '{}')
  } catch {
    message.error('JSON 解析失败，请检查格式')
    return
  }

  savingConfigSkillId.value = editingSkill.value.id
  try {
    await desktopApi.cloud.updateInstanceSkill(selectedInstanceId.value, editingSkill.value.skillId, {
      config: nextConfig,
    })
    await loadTargetSkills(selectedInstanceId.value)
    message.success('配置已保存')
    editingSkill.value = null
  } catch (error) {
    message.error(error instanceof Error ? error.message : '保存配置失败')
  } finally {
    savingConfigSkillId.value = null
  }
}

async function confirmUninstall() {
  if (!uninstallingSkill.value) return
  const target = uninstallingSkill.value
  try {
    const targetSlug =
      target.skill?.slug || catalogSkillById.value.get(target.skillId)?.slug || ''
    await desktopApi.cloud.uninstallSkill(selectedInstanceId.value, target.skillId)
    if (targetSlug) {
      const stateKey = buildAutoSyncStateKey(selectedInstanceId.value, targetSlug)
      setAutoSyncRetryState(stateKey, null)
      setAutoSyncSuppressedUntil(stateKey, Date.now() + autoSyncSuppressAfterUninstallMs)
    }
    await loadTargetSkills(selectedInstanceId.value)
    message.success('技能已卸载')
    uninstallingSkill.value = null
  } catch (error) {
    message.error(error instanceof Error ? error.message : '卸载技能失败')
  }
}

watch(selectedInstanceId, async (value, oldValue) => {
  const normalized = normalizeInstanceId(value)
  writeStoredTargetId(normalized)
  if (!ready.value || normalized === normalizeInstanceId(oldValue)) return
  try {
    await loadTargetSkills(normalized)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '加载实例技能失败')
  }
})

watch(
  () => activeView.value,
  (view, previousView) => {
    if (view !== 'installed' || view === previousView) return
    const normalized = normalizeInstanceId(selectedInstanceId.value)
    if (!ready.value || !isLoggedIn.value || !normalized) return
    void loadTargetSkills(normalized, { silent: true }).catch(() => {})
  },
)

watch([isLoggedIn, selectedInstanceId], () => {
  startInstalledSkillPolling()
})

onMounted(() => {
  void load()
})

onBeforeUnmount(() => {
  stopInstalledSkillPolling()
})
</script>

<template>
  <div class="desktop-page">
    <section class="desktop-panel flex min-h-0 flex-1 overflow-hidden p-5">
      <div class="grid min-h-0 flex-1 gap-4 lg:grid-cols-[320px_minmax(0,1fr)]">
        <div class="desktop-panel-muted skills-overview-shell min-h-0 overflow-hidden px-4 py-4">
          <div class="desktop-scrollbar flex h-full min-h-0 flex-col gap-4 overflow-y-auto pr-1">
            <div class="min-w-0">
              <div class="desktop-section-title">技能中心</div>
              <div class="desktop-section-copy mt-1">
                当前先对齐 soul-web 的远程技能目录和实例管理结构，后续再补本地发现和外部导入。
              </div>
              <div v-if="!isLoggedIn" class="mt-3 flex flex-wrap gap-2">
                <NButton
                  v-if="!isLoggedIn"
                  type="primary"
                  strong
                  class="desktop-elevated-button"
                  @click="router.push('/desktop/login')"
                >
                  登录云端
                </NButton>
              </div>
            </div>

            <div class="skills-view-switcher">
              <button
                v-for="view in visibleViewOptions"
                :key="view.key"
                type="button"
                class="skills-view-tab"
                :class="activeView === view.key ? 'skills-view-tab-active' : ''"
                @click="activeView = view.key"
              >
                <span class="text-[13px] font-semibold">{{ view.label }}</span>
                <span class="mt-1 text-[11px] text-[var(--desktop-soft)]">{{ view.description }}</span>
              </button>
            </div>

            <div class="skills-target-merged">
              <div class="desktop-kicker">当前目标</div>
              <div v-if="selectedWorkspaceSummary" class="mt-3 space-y-3">
                <div>
                  <div class="text-sm font-semibold text-slate-900">
                    {{ selectedWorkspaceSummary.workspace.name }}
                  </div>
                </div>
              </div>
              <div v-else class="mt-3 text-sm leading-7 text-[var(--desktop-muted)]">
                选择一个远程实例后，Catalog 将按当前实例返回兼容性结果。
              </div>

              <NSelect
                v-model:value="selectedInstanceId"
                class="mt-4"
                :options="workspaceOptions"
                :disabled="!workspaceOptions.length"
                placeholder="选择远程实例"
              />

              <div class="mt-4 grid grid-cols-3 gap-2">
                <div class="skills-side-stat">
                  <div class="skills-side-stat-label">Catalog</div>
                  <div class="skills-side-stat-value">{{ catalogEntries.length }}</div>
                  <div class="skills-side-stat-copy">当前目录技能数</div>
                </div>
                <div class="skills-side-stat">
                  <div class="skills-side-stat-label">Ready</div>
                  <div class="skills-side-stat-value">{{ compatibleCatalogCount }}</div>
                  <div class="skills-side-stat-copy">可直接安装或升级</div>
                </div>
                <div class="skills-side-stat">
                  <div class="skills-side-stat-label">Installed</div>
                  <div class="skills-side-stat-value">{{ installedSkillCount }}</div>
                  <div class="skills-side-stat-copy">{{ enabledInstalledCount }} 个已启用</div>
                </div>
              </div>

              <div class="mt-4 text-xs leading-6 text-[var(--desktop-muted)]">
                `Catalog` 和 `Installed` 都围绕这里的实例上下文。未选择实例时只展示通用云端目录，不开放安装动作。
              </div>
              <div
                v-if="blockedCatalogCount && activeView === 'catalog'"
                class="mt-3 rounded-2xl bg-amber-50 px-3 py-2 text-xs leading-6 text-amber-900"
              >
                当前实例有 {{ blockedCatalogCount }} 个技能未通过依赖检查，需先补齐命令、环境变量或系统能力。
              </div>
            </div>
          </div>
        </div>

        <div class="desktop-panel-strong skills-list-shell min-h-0 min-w-0 overflow-hidden">
          <div class="flex h-full min-h-0 flex-col">
            <div class="skills-list-header">
              <div>
                <div class="text-[15px] font-semibold text-slate-900">{{ currentViewHeading }}</div>
                <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">{{ currentViewDescription }}</div>
              </div>

              <div class="skills-list-toolbar">
                <div v-if="activeView === 'installed'" class="flex justify-end">
                  <NButton
                    size="small"
                    secondary
                    :loading="targetLoading"
                    :disabled="!selectedWorkspaceSummary"
                    @click="refreshInstalledDiscovery"
                  >
                    刷新安装发现
                  </NButton>
                </div>
                <div
                  v-if="activeView === 'catalog' || activeView === 'installed'"
                  class="grid gap-2 md:grid-cols-[minmax(0,1fr)_9rem]"
                >
                  <NInput
                    v-model:value="searchQuery"
                    clearable
                    placeholder="搜索技能名、描述、slug、标签"
                  />
                  <NSelect
                    v-model:value="selectedCategory"
                    :options="categoryOptions"
                    placeholder="全部分类"
                  />
                </div>
              </div>
            </div>

            <div class="desktop-scrollbar skills-list-body min-h-0 flex-1 overflow-auto">
              <NSpin :show="loading || targetLoading" class="skills-list-spin block h-full">
                <div v-if="!isLoggedIn" class="flex h-full min-h-[360px] items-center justify-center">
                  <div class="desktop-panel-muted max-w-[520px] px-6 py-8 text-center">
                    <div class="text-[34px] opacity-60">🔐</div>
                    <div class="mt-3 text-[18px] font-semibold text-slate-900">登录后查看云端技能</div>
                    <div class="mt-2 text-sm leading-7 text-[var(--desktop-muted)]">
                      账号登录后可以浏览云端技能目录，并按当前 desktop 绑定的 soul-web 远程实例直接安装。
                    </div>
                    <NButton class="mt-5" type="primary" strong @click="router.push('/desktop/login')">
                      去登录
                    </NButton>
                  </div>
                </div>
                <div
                  v-else-if="activeView === 'catalog'"
                  class="min-h-full pr-1 pb-4"
                >
                  <NEmpty
                    v-if="filteredCatalogEntries.length === 0"
                    class="mt-14"
                    :description="catalogEmptyDescription"
                  />
                  <div
                    v-else
                    class="grid content-start gap-3 [grid-template-columns:repeat(auto-fill,minmax(280px,1fr))]"
                  >
                    <article
                      v-for="entry in filteredCatalogEntries"
                      :key="entry.skill.id"
                      class="skills-card"
                    >
                      <div class="flex items-start gap-3">
                        <div class="pt-0.5 text-[30px] leading-none">
                          {{ categoryEmoji[entry.skill.category] ?? '📦' }}
                        </div>
                        <div class="min-w-0 flex-1">
                          <div class="flex flex-wrap items-center gap-2">
                            <div class="truncate text-[15px] font-semibold text-slate-900">
                              {{ entry.skill.displayName }}
                            </div>
                            <NTag size="small" :bordered="false">
                              {{ categoryLabel[entry.skill.category] ?? entry.skill.category }}
                            </NTag>
                            <NTag v-if="entry.skill.isBuiltin" size="small" type="info">内置</NTag>
                          </div>

                          <div class="mt-2 flex flex-wrap gap-2">
                            <NTag size="small">{{ getSkillStatusLabel(entry.skill) }}</NTag>
                            <NTag size="small" :bordered="false">
                              {{ sourceLabel[entry.skill.sourceType] ?? entry.skill.sourceType }}
                            </NTag>
                            <NTag size="small" :bordered="false">
                              {{ visibilityLabel[entry.skill.visibility] ?? entry.skill.visibility }}
                            </NTag>
                            <NTag
                              v-if="entry.compatible === true"
                              size="small"
                              type="success"
                            >
                              兼容当前实例
                            </NTag>
                            <NTag
                              v-else-if="entry.compatible === false"
                              size="small"
                              type="warning"
                            >
                              需补依赖
                            </NTag>
                          </div>

                          <div class="mt-3 text-sm leading-7 text-[var(--desktop-muted)]">
                            {{ entry.skill.description || '暂无描述' }}
                          </div>

                          <div class="mt-3 flex flex-wrap gap-2 text-xs text-[var(--desktop-soft)]">
                            <span>当前版本 v{{ entry.skill.version }}</span>
                            <span>安装 {{ entry.skill.installCount }} 次</span>
                            <span>创建于 {{ formatDateTime(entry.skill.createdAt) }}</span>
                          </div>

                          <div class="mt-3 flex flex-wrap gap-2">
                            <span
                              v-for="tag in entry.skill.tags.slice(0, 4)"
                              :key="`${entry.skill.id}-${tag}`"
                              class="skills-meta-chip"
                            >
                              {{ tag }}
                            </span>
                            <span
                              v-for="bin in entry.skill.requiresBins.slice(0, 3)"
                              :key="`${entry.skill.id}-bin-${bin}`"
                              class="skills-meta-chip"
                            >
                              命令 {{ bin }}
                            </span>
                            <span
                              v-for="env in entry.skill.requiresEnv.slice(0, 3)"
                              :key="`${entry.skill.id}-env-${env}`"
                              class="skills-meta-chip"
                            >
                              环境变量 {{ env }}
                            </span>
                          </div>

                          <div
                            v-if="entry.missingBins.length || entry.missingEnv.length || entry.osMismatch"
                            class="mt-3 rounded-2xl bg-amber-50 px-3 py-3 text-xs leading-6 text-amber-900"
                          >
                            <div v-if="entry.missingBins.length">缺少命令：{{ entry.missingBins.join('、') }}</div>
                            <div v-if="entry.missingEnv.length">缺少环境变量：{{ entry.missingEnv.join('、') }}</div>
                            <div v-if="entry.osMismatch">当前实例系统不匹配</div>
                          </div>
                        </div>
                      </div>

                      <div class="mt-5 flex items-center justify-between gap-3">
                        <div class="text-xs leading-6 text-[var(--desktop-muted)]">
                          <template v-if="entry.latestApprovedRelease">
                            目标 Release v{{ entry.latestApprovedRelease.version }}
                          </template>
                          <template v-else>
                            当前暂无可安装 Release
                          </template>
                        </div>
                        <NButton
                          size="small"
                          :secondary="getCatalogAction(entry).secondary"
                          :loading="getCatalogAction(entry).loading"
                          :disabled="getCatalogAction(entry).disabled"
                          type="primary"
                          @click="handleInstall(entry)"
                        >
                          {{ getCatalogAction(entry).label }}
                        </NButton>
                      </div>
                    </article>
                  </div>
                </div>

                <div
                  v-else-if="activeView === 'installed'"
                  class="min-h-full pr-1 pb-4"
                >
                  <NEmpty
                    v-if="filteredInstalledEntries.length === 0"
                    class="mt-14"
                    :description="installedEmptyDescription"
                  />
                  <div v-else class="flex flex-col gap-3">
                    <article
                      v-for="item in filteredInstalledEntries"
                      :key="item.key"
                      class="skills-card"
                    >
                      <div class="flex flex-wrap items-start justify-between gap-4">
                        <div class="min-w-0 flex-1">
                          <div class="flex flex-wrap items-center gap-2">
                            <div class="truncate text-[15px] font-semibold text-slate-900">
                              {{ item.displayName }}
                            </div>
                            <NTag
                              size="small"
                              :type="item.kind === 'remote' ? (item.enabled ? 'success' : 'default') : 'warning'"
                            >
                              {{ item.kind === 'remote' ? (item.enabled ? '启用中' : '已停用') : '目录发现' }}
                            </NTag>
                            <NTag v-if="item.installState" size="small" :bordered="false">
                              {{ item.installState }}
                            </NTag>
                            <NTag v-if="item.category" size="small" :bordered="false">
                              {{ categoryLabel[item.category] ?? item.category }}
                            </NTag>
                            <NTag
                              v-if="item.runtimeStatus"
                              size="small"
                              :type="runtimeTagType[item.runtimeStatus] ?? 'default'"
                            >
                              {{ runtimeLabel[item.runtimeStatus] ?? item.runtimeStatus }}
                            </NTag>
                          </div>

                          <div class="mt-2 text-sm leading-7 text-[var(--desktop-muted)]">
                            {{ item.description }}
                          </div>

                          <div class="mt-3 flex flex-wrap gap-2 text-xs text-[var(--desktop-soft)]">
                            <span>Skill ID {{ item.skillId }}</span>
                            <span v-if="item.release">Release v{{ item.release.version }}</span>
                            <span>安装于 {{ formatDateTime(item.installedAt) }}</span>
                            <span v-if="item.lastSyncedAt">最近同步 {{ formatDateTime(item.lastSyncedAt) }}</span>
                          </div>

                          <div
                            v-if="item.sourcePaths.length"
                            class="mt-3 rounded-2xl bg-slate-50 px-3 py-3 text-xs leading-6 text-[var(--desktop-muted)]"
                          >
                            发现目录：{{ item.sourcePaths.join('、') }}
                          </div>

                          <div
                            v-if="item.lastError"
                            class="mt-3 rounded-2xl bg-rose-50 px-3 py-3 text-xs leading-6 text-rose-900"
                          >
                            {{ item.lastError }}
                          </div>
                        </div>

                        <div class="flex min-w-[220px] flex-col items-end gap-3">
                          <template v-if="item.remoteItem">
                            <div class="flex items-center gap-2">
                              <span class="text-xs text-[var(--desktop-muted)]">启用</span>
                              <NSwitch
                                :value="item.enabled"
                                size="small"
                                :loading="togglingSkillId === item.remoteItem.id"
                                @update:value="handleToggleEnabled(item.remoteItem)"
                              />
                            </div>
                            <div class="flex flex-wrap justify-end gap-2">
                              <NButton size="small" secondary @click="openConfigModal(item.remoteItem)">配置</NButton>
                              <NButton
                                size="small"
                                type="error"
                                ghost
                                :disabled="item.skill?.isBuiltin"
                                @click="uninstallingSkill = item.remoteItem"
                              >
                                卸载
                              </NButton>
                            </div>
                          </template>
                          <div
                            v-else
                            class="max-w-[220px] rounded-2xl bg-amber-50 px-3 py-3 text-xs leading-6 text-amber-900"
                          >
                            {{ item.discoveryHint || '仅从实例目录发现，当前还没有对应的平台安装记录。' }}
                          </div>
                        </div>
                      </div>
                    </article>
                  </div>
                </div>
                <div v-else class="flex h-full items-center justify-center">
                  <NEmpty description="该视图暂未开放" />
                </div>
              </NSpin>
            </div>
          </div>
        </div>
      </div>
    </section>

    <NModal
      :show="!!editingSkill"
      preset="card"
      title="技能配置（JSON）"
      :style="{ width: '680px', maxWidth: 'calc(100vw - 32px)' }"
      @update:show="(value) => { if (!value) editingSkill = null }"
    >
      <div class="text-sm leading-7 text-[var(--desktop-muted)]">
        更新后会直接写入当前远程实例的技能配置。
      </div>
      <NInput
        v-model:value="editingConfig"
        class="mt-4"
        type="textarea"
        :autosize="{ minRows: 10, maxRows: 18 }"
        placeholder="{}"
        style="font-family: Consolas, 'SFMono-Regular', monospace; font-size: 13px"
      />
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="editingSkill = null">取消</NButton>
          <NButton
            type="primary"
            strong
            :loading="savingConfigSkillId === editingSkill?.id"
            @click="saveConfig"
          >
            保存配置
          </NButton>
        </div>
      </template>
    </NModal>

    <DesktopConfirmModal
      :show="!!uninstallingSkill"
      title="卸载技能"
      message="这会从当前远程实例移除技能。技能包仍会保留在云端目录里。"
      confirm-text="确认卸载"
      danger
      @update:show="(value) => { if (!value) uninstallingSkill = null }"
      @confirm="confirmUninstall"
    />
  </div>
</template>

<style scoped>
.skills-overview-shell {
  position: relative;
  overflow: hidden;
}

.skills-view-switcher {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

.skills-view-tab {
  display: flex;
  width: 100%;
  min-width: 0;
  min-height: 72px;
  flex-direction: column;
  align-items: flex-start;
  border: 1px solid var(--desktop-chip-border);
  background: var(--desktop-chip-bg);
  border-radius: 18px;
  padding: 10px 11px;
  color: var(--desktop-muted);
  transition:
    border-color 0.18s ease,
    background 0.18s ease,
    color 0.18s ease,
    transform 0.18s ease;
}

.skills-view-tab:hover {
  border-color: var(--desktop-chip-hover-border);
  background: var(--desktop-chip-hover-bg);
  color: var(--desktop-brand-strong);
  transform: translateY(-1px);
}

.skills-view-tab-active {
  border-color: rgba(24, 160, 88, 0.28);
  background: linear-gradient(180deg, rgba(24, 160, 88, 0.12) 0%, rgba(24, 160, 88, 0.05) 100%);
  color: var(--desktop-brand-strong);
}

.skills-target-merged {
  border: 1px solid rgba(15, 23, 42, 0.08);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.78) 0%, rgba(247, 249, 251, 0.96) 100%),
    radial-gradient(circle at top right, rgba(24, 160, 88, 0.08), transparent 48%);
  border-radius: 24px;
  padding: 18px;
  box-shadow:
    0 12px 32px rgba(15, 23, 42, 0.04),
    inset 0 1px 0 rgba(255, 255, 255, 0.7);
}

.skills-list-shell {
  display: flex;
  flex-direction: column;
  min-width: 0;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.94) 0%, rgba(251, 252, 252, 1) 100%);
}

.skills-list-header {
  display: grid;
  gap: 12px;
  padding: 16px 16px 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.skills-list-toolbar {
  display: grid;
  gap: 10px;
}

.skills-list-body {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  flex-direction: column;
  padding: 14px 16px 16px;
}

.skills-list-spin {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  flex-direction: column;
}

:deep(.skills-list-spin > .n-spin-container) {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: visible;
  flex-direction: column;
}

:deep(.skills-list-spin > .n-spin-container > .n-spin-content) {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  overflow: visible;
  flex-direction: column;
}

.skills-card {
  border: 1px solid var(--desktop-border);
  background: linear-gradient(180deg, var(--desktop-panel) 0%, var(--desktop-panel-strong) 100%);
  border-radius: 20px;
  padding: 18px;
  box-shadow: var(--desktop-shadow);
}

.skills-side-stat {
  border: 1px solid var(--desktop-border);
  background: rgba(255, 255, 255, 0.66);
  border-radius: 16px;
  padding: 10px;
}

.skills-side-stat-label {
  font-size: 11px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.skills-side-stat-value {
  margin-top: 6px;
  font-size: 22px;
  font-weight: 600;
  letter-spacing: -0.03em;
  color: var(--desktop-text);
}

.skills-side-stat-copy {
  margin-top: 4px;
  font-size: 11px;
  line-height: 1.5;
  color: var(--desktop-muted);
}

.skills-meta-chip {
  border: 1px solid var(--desktop-chip-border);
  background: var(--desktop-chip-bg);
  border-radius: 999px;
  padding: 4px 10px;
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.4;
}

@media (min-width: 1100px) {
  .skills-list-header {
    grid-template-columns: minmax(0, 1fr) minmax(300px, 380px);
    align-items: end;
  }
}
</style>
