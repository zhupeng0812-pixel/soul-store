<script setup lang="ts">
import { computed, inject, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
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
import { desktopFeedbackCopy, resolveDesktopFeedbackMessage } from '../copy/feedback'
import { useDesktopCommands } from '../commands/command-context'
import {
  DESKTOP_SKILLS_SEARCH_REQUEST,
  type DesktopSkillsSearchRequestDetail,
} from '../commands/command-events'
import DesktopConfirmModal from '../components/DesktopConfirmModal.vue'
import DesktopOverflowTooltip from '../components/DesktopOverflowTooltip.vue'
import DesktopRuntimeSkillEnableDialog from '../components/DesktopRuntimeSkillEnableDialog.vue'
import { useDesktopTitlebarActions } from '../titlebar'
import type {
  DesktopCloudSession,
  DesktopRemoteEnvironmentDiagnosis,
  DesktopRemoteInstanceSkillCatalogItem,
  DesktopRemoteRuntimeSkillEntry,
  DesktopRemoteRuntimeSkillList,
  DesktopRemoteRuntimeSkillMismatch,
  DesktopRemoteRuntimeSkillPlatformInstall,
  DesktopRemoteWorkspaceSummary,
} from '../types'
import {
  DesktopWorkspaceContextKey,
  type DesktopWorkspaceContextValue,
} from '../workspace/context'
import {
  buildRemoteWorkspaceToolActions,
  buildWorkspaceModeActions,
} from '../workspace/titlebar-actions'

type SkillsCenterView = 'catalog' | 'installed'

interface RuntimeSkillCardEntry {
  key: string
  slug: string
  displayName: string
  description: string
  scope: string
  sourceRoot?: string | null
  category: string
  enabled: boolean
  installed: boolean
  path: string
  updatedAt?: string | null
  config: Record<string, unknown>
  platformInstall: DesktopRemoteRuntimeSkillPlatformInstall | null
  installState?: string | null
  runtimeStatus?: string | null
  installedAt?: string | null
  lastSyncedAt?: string | null
  lastError?: string | null
  skillId?: string | null
  releaseVersion?: string | null
  isBuiltin: boolean
  sourceType?: string | null
  visibility?: string | null
  managementHint?: string | null
  catalogMatch: DesktopRemoteInstanceSkillCatalogItem | null
  catalogSkillId?: string | null
  catalogReleaseId?: string | null
  installable: boolean
  installDisabledReason?: string | null
}

interface RuntimeSkillMismatchCard {
  key: string
  slug: string
  displayName: string
  category: string
  enabled: boolean
  reason: string
  config: Record<string, unknown>
  platformInstall: DesktopRemoteRuntimeSkillPlatformInstall
  lastSyncedAt?: string | null
  lastError?: string | null
  installedAt: string
  skillId: string
  isBuiltin: boolean
}

const runtimeSkillPollIntervalMs = 60_000
const targetStorageKey = 'soul-desktop.skills.selected-instance-id'
const pendingSkillsSearchStorageKey = 'soul-desktop.skills.pending-search-query'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const desktopCommands = useDesktopCommands()
const skillsFeedback = desktopFeedbackCopy.skills
const workspaceContext = inject<DesktopWorkspaceContextValue | null>(DesktopWorkspaceContextKey, null)
const scopedWorkspace = computed(() => workspaceContext?.workspace.value || null)
const workspaceMode = computed(() => route.name === 'DesktopWorkspaceSkills')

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

const installStateLabel: Record<string, string> = {
  installed: '已纳管',
  failed: '同步失败',
}

const installStateTagType: Record<string, 'default' | 'info' | 'success' | 'warning' | 'error'> = {
  installed: 'default',
  failed: 'error',
}

const runtimeScopeLabel: Record<string, string> = {
  workspace: '工作区',
  managed: '用户',
  bundled: '随镜像',
}

const viewOptions: Array<{ key: SkillsCenterView; label: string; description: string }> = [
  { key: 'catalog', label: 'Catalog', description: '运行时可发现的全部技能' },
  { key: 'installed', label: '已启用', description: '当前 agent 配置已启用的技能' },
]

const categoryOptions = [
  { label: '全部分类', value: '' },
  { label: '工具', value: 'tool' },
  { label: '策略', value: 'strategy' },
  { label: '集成', value: 'integration' },
  { label: '工作流', value: 'workflow' },
]

const loading = ref(true)
const targetLoading = ref(false)
const ready = ref(false)
const session = ref<DesktopCloudSession | null>(null)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const runtimeSnapshot = ref<DesktopRemoteRuntimeSkillList | null>(null)
const instanceSkillCatalog = ref<DesktopRemoteInstanceSkillCatalogItem[]>([])
const activeView = ref<SkillsCenterView>('catalog')
const selectedInstanceId = ref('')
const searchQuery = ref('')
const selectedCategory = ref('')
const searchInputRef = ref<{ focus: () => void } | null>(null)
const togglingSkillKey = ref<string | null>(null)
const installingSkillKey = ref<string | null>(null)
const savingConfigSkillId = ref<string | null>(null)
const editingSkill = ref<DesktopRemoteRuntimeSkillPlatformInstall | null>(null)
const editingConfig = ref('{}')
const expandedDescriptionKeys = ref<string[]>([])
const showRuntimeSkillEnableDialog = ref(false)
const uninstallingSkill = ref<{
  displayName: string
  install: DesktopRemoteRuntimeSkillPlatformInstall
} | null>(null)
const environmentDiagnosis = ref<DesktopRemoteEnvironmentDiagnosis | null>(null)
const environmentDiagnosisSkillName = ref('')
let unregisterCommands: (() => void) | null = null

const isLoggedIn = computed(() => Boolean(session.value?.loggedIn))

function normalizeInstanceId(value: string | null | undefined) {
  return String(value || '')
    .trim()
    .replace(/^urn:uuid:/i, '')
    .replace(/^\$+/, '')
}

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

function formatCompactDateTime(value: string | null | undefined) {
  if (!value) return '未记录'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function shouldShowDescriptionToggle(description: string | null | undefined) {
  return String(description || '').trim().length > 88
}

function isDescriptionExpanded(key: string) {
  return expandedDescriptionKeys.value.includes(key)
}

function toggleDescription(key: string) {
  if (isDescriptionExpanded(key)) {
    expandedDescriptionKeys.value = expandedDescriptionKeys.value.filter((value) => value !== key)
    return
  }
  expandedDescriptionKeys.value = [...expandedDescriptionKeys.value, key]
}

function resetExpandedDescriptions() {
  expandedDescriptionKeys.value = []
}

function resolveSkillVersion(item: RuntimeSkillCardEntry) {
  return item.releaseVersion || item.catalogMatch?.latestApprovedRelease?.version || '未发布'
}

function resolvePlatformStatus(item: RuntimeSkillCardEntry) {
  if (!item.platformInstall) {
    return item.enabled ? '运行时已启用' : '仅目录存在'
  }
  return item.enabled ? '平台纳管并启用' : '平台纳管未启用'
}

function buildInstallDisabledReason(catalogMatch: DesktopRemoteInstanceSkillCatalogItem | null) {
  if (!catalogMatch) return null
  const reasons: string[] = []
  if (!catalogMatch.latestApprovedRelease?.id) {
    reasons.push('平台暂无可安装版本')
  }
  if (catalogMatch.osMismatch) {
    reasons.push('当前实例系统不兼容')
  }
  if (catalogMatch.missingBins.length) {
    reasons.push(`缺少依赖：${catalogMatch.missingBins.join('、')}`)
  }
  if (catalogMatch.missingEnv.length) {
    reasons.push(`缺少环境变量：${catalogMatch.missingEnv.join('、')}`)
  }
  return reasons.join('；') || null
}

function buildRuntimeSkillCard(
  entry: DesktopRemoteRuntimeSkillEntry,
  catalogMatch: DesktopRemoteInstanceSkillCatalogItem | null,
): RuntimeSkillCardEntry {
  const platformInstall = entry.platformInstall ?? null
  const platformSkill = platformInstall?.skill ?? catalogMatch?.skill ?? null
  const effectiveEnabled =
    platformInstall?.enabled !== undefined ? Boolean(platformInstall.enabled) : entry.enabled
  const description =
    platformSkill?.description || (typeof entry.description === 'string' ? entry.description.trim() : '')
  const managementHint = platformInstall
    ? (!effectiveEnabled ? '平台记录已存在，但当前配置尚未启用这个技能。' : null)
    : (effectiveEnabled ? '当前实例已通过运行时配置启用这个技能，暂时没有平台纳管记录。' : null)
  return {
    key: `${entry.slug}:${entry.path}`,
    slug: entry.slug,
    displayName: platformSkill?.displayName ?? entry.slug,
    description,
    scope: entry.scope,
    sourceRoot: entry.sourceRoot ?? null,
    category: platformSkill?.category ?? '',
    enabled: effectiveEnabled,
    installed: true,
    path: entry.path,
    updatedAt: entry.updatedAt ?? null,
    config: entry.config || {},
    platformInstall,
    installState: platformInstall?.installState ?? null,
    runtimeStatus: platformInstall?.runtimeStatus ?? null,
    installedAt: platformInstall?.installedAt ?? null,
    lastSyncedAt: platformInstall?.lastSyncedAt ?? null,
    lastError: platformInstall?.lastError ?? null,
    skillId: platformInstall?.skillId ?? null,
    releaseVersion: platformInstall?.release?.version ?? null,
    isBuiltin: Boolean(platformSkill?.isBuiltin),
    sourceType: platformSkill?.sourceType ?? null,
    visibility: platformSkill?.visibility ?? null,
    managementHint,
    catalogMatch,
    catalogSkillId: catalogMatch?.skill.id ?? null,
    catalogReleaseId: catalogMatch?.latestApprovedRelease?.id ?? null,
    installable: !platformInstall && !effectiveEnabled,
    installDisabledReason: buildInstallDisabledReason(catalogMatch),
  }
}

function buildMismatchCard(item: DesktopRemoteRuntimeSkillMismatch): RuntimeSkillMismatchCard {
  const platformSkill = item.platformInstall.skill ?? null
  return {
    key: `mismatch:${item.platformInstall.id}`,
    slug: item.slug,
    displayName: platformSkill?.displayName ?? item.slug,
    category: platformSkill?.category ?? '',
    enabled: item.enabled,
    reason: item.reason || '平台安装记录存在，但当前运行时技能目录中不存在该技能目录。',
    config: item.config || {},
    platformInstall: item.platformInstall,
    lastSyncedAt: item.platformInstall.lastSyncedAt ?? null,
    lastError: item.platformInstall.lastError ?? null,
    installedAt: item.platformInstall.installedAt,
    skillId: item.platformInstall.skillId,
    isBuiltin: Boolean(platformSkill?.isBuiltin),
  }
}

function sortSkillCards(left: RuntimeSkillCardEntry, right: RuntimeSkillCardEntry) {
  if (left.enabled !== right.enabled) return left.enabled ? -1 : 1
  return left.displayName.localeCompare(right.displayName, 'zh-CN')
}

function matchesFilters(item: {
  displayName: string
  slug: string
  category: string
  description?: string
  skillId?: string | null
  path?: string | null
  reason?: string | null
}) {
  if (selectedCategory.value && item.category !== selectedCategory.value) {
    return false
  }
  const query = searchQuery.value.trim().toLowerCase()
  if (!query) return true
  const haystack = [
    item.displayName,
    item.slug,
    item.category,
    item.description || '',
    item.skillId || '',
    item.path || '',
    item.reason || '',
  ]
    .join(' ')
    .toLowerCase()
  return haystack.includes(query)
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
    (workspaceMode.value
      && workspaceContext?.remoteWorkspaceSummary.value
      && normalizeInstanceId(workspaceContext.remoteWorkspaceSummary.value.workspace.remoteInstanceId) === selected
      ? workspaceContext.remoteWorkspaceSummary.value
      : null)
    ||
    remoteWorkspaces.value.find(
      (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === selected,
    ) || null
  )
})

const currentAgentId = computed(() => runtimeSnapshot.value?.currentAgentId || 'main')
const runtimeRoot = computed(() => runtimeSnapshot.value?.root || '/app/skills')
const runtimeRoots = computed(() => runtimeSnapshot.value?.roots ?? [])
const runtimeRootDisplay = computed(() => {
  const availableRoots = runtimeRoots.value.filter((item) => item.exists)
  if (availableRoots.length) {
    return availableRoots
      .map((item) => `${runtimeScopeLabel[item.scope] ?? item.scope} ${item.path}`)
      .join(' / ')
  }
  if (runtimeRoots.value.length) {
    return runtimeRoots.value
      .map((item) => `${runtimeScopeLabel[item.scope] ?? item.scope} ${item.path}`)
      .join(' / ')
  }
  return runtimeRoot.value
})
const instanceCatalogBySlug = computed(
  () => new Map(instanceSkillCatalog.value.map((item) => [item.skill.slug, item] as const)),
)
const runtimeSkillEntries = computed(() =>
  [...(runtimeSnapshot.value?.entries ?? [])]
    .map((entry) => buildRuntimeSkillCard(entry, instanceCatalogBySlug.value.get(entry.slug) ?? null))
    .sort(sortSkillCards),
)
const mismatchEntries = computed(() =>
  [...(runtimeSnapshot.value?.mismatches ?? [])]
    .map(buildMismatchCard)
    .sort((left, right) => left.displayName.localeCompare(right.displayName, 'zh-CN')),
)

const filteredCatalogEntries = computed(() =>
  runtimeSkillEntries.value.filter((item) =>
    matchesFilters({
      displayName: item.displayName,
      slug: item.slug,
      category: item.category,
      description: item.description,
      skillId: item.skillId,
      path: item.path,
    }),
  ),
)

const filteredInstalledEntries = computed(() =>
  runtimeSkillEntries.value.filter(
    (item) =>
      item.enabled &&
      matchesFilters({
        displayName: item.displayName,
        slug: item.slug,
        category: item.category,
        description: item.description,
        skillId: item.skillId,
        path: item.path,
      }),
  ),
)

const filteredMismatches = computed(() =>
  mismatchEntries.value.filter((item) =>
    matchesFilters({
      displayName: item.displayName,
      slug: item.slug,
      category: item.category,
      skillId: item.skillId,
      reason: item.reason,
    }),
  ),
)

const currentViewEntries = computed(() =>
  activeView.value === 'installed' ? filteredInstalledEntries.value : filteredCatalogEntries.value,
)

const runtimeSkillCount = computed(() => runtimeSkillEntries.value.length)
const installedSkillCount = computed(() =>
  runtimeSkillEntries.value.filter((item) => item.enabled).length,
)
const uninstalledSkillCount = computed(() => runtimeSkillCount.value - installedSkillCount.value)
const mismatchCount = computed(() => mismatchEntries.value.length)
const unmanagedSkillCount = computed(
  () => runtimeSkillEntries.value.filter((item) => !item.platformInstall).length,
)

const currentViewHeading = computed(() =>
  activeView.value === 'installed' ? '已启用' : 'Catalog',
)

const currentViewDescription = computed(() =>
  activeView.value === 'installed'
    ? '只展示当前 agent 配置已启用的技能。'
    : '展示当前运行时可发现的全部技能，并显示当前配置是否启用。',
)

const currentViewCount = computed(() => currentViewEntries.value.length)

const catalogEmptyDescription = computed(() => {
  if (!selectedWorkspaceSummary.value) return '请选择一个远程实例查看运行时技能'
  if (!runtimeSnapshot.value?.rootExists) return `${runtimeRootDisplay.value} 当前不存在`
  if (!filteredCatalogEntries.value.length && (searchQuery.value || selectedCategory.value)) {
    return '没有匹配当前筛选条件的技能'
  }
  return '当前运行时技能目录下没有可展示的技能'
})

const installedEmptyDescription = computed(() => {
  if (!selectedWorkspaceSummary.value) return '请选择一个远程实例查看已启用技能'
  if (!runtimeSnapshot.value?.rootExists) return `${runtimeRootDisplay.value} 当前不存在`
  if (!filteredInstalledEntries.value.length && (searchQuery.value || selectedCategory.value)) {
    return '没有匹配当前筛选条件的已启用技能'
  }
  return '当前 agent 配置下还没有已启用技能'
})

const currentViewEmptyDescription = computed(() =>
  activeView.value === 'installed'
    ? installedEmptyDescription.value
    : catalogEmptyDescription.value,
)

const unifiedCatalogEmptyDescription = computed(() => {
  if (!selectedWorkspaceSummary.value) return desktopFeedbackCopy.skills.catalogNeedTarget
  if (!runtimeSnapshot.value?.rootExists) return desktopFeedbackCopy.skills.rootMissing(runtimeRootDisplay.value)
  if (!filteredCatalogEntries.value.length && (searchQuery.value || selectedCategory.value)) {
    return desktopFeedbackCopy.skills.filterNoCatalog
  }
  return desktopFeedbackCopy.skills.emptyCatalog
})

const unifiedInstalledEmptyDescription = computed(() => {
  if (!selectedWorkspaceSummary.value) return desktopFeedbackCopy.skills.installedNeedTarget
  if (!runtimeSnapshot.value?.rootExists) return desktopFeedbackCopy.skills.rootMissing(runtimeRootDisplay.value)
  if (!filteredInstalledEntries.value.length && (searchQuery.value || selectedCategory.value)) {
    return desktopFeedbackCopy.skills.filterNoInstalled
  }
  return desktopFeedbackCopy.skills.emptyInstalled
})

const unifiedCurrentViewEmptyDescription = computed(() =>
  activeView.value === 'installed'
    ? unifiedInstalledEmptyDescription.value
    : unifiedCatalogEmptyDescription.value,
)

let runtimeSkillPollTimer: ReturnType<typeof window.setInterval> | null = null

useDesktopTitlebarActions(() =>
  [
    ...buildWorkspaceModeActions(
      scopedWorkspace.value,
      route.name ? String(route.name) : null,
      String(route.query.mode || ''),
      router,
    ),
    ...buildRemoteWorkspaceToolActions(
      scopedWorkspace.value,
      route.name ? String(route.name) : null,
      router,
    ),
  ],
)

function resetRuntimeState() {
  remoteWorkspaces.value = []
  runtimeSnapshot.value = null
  instanceSkillCatalog.value = []
  selectedInstanceId.value = ''
  resetExpandedDescriptions()
  installingSkillKey.value = null
  editingSkill.value = null
  showRuntimeSkillEnableDialog.value = false
  uninstallingSkill.value = null
}

async function loadTargetSkills(instanceId: string, options: { silent?: boolean } = {}) {
  const normalizedInstanceId = normalizeInstanceId(instanceId)
  if (!normalizedInstanceId) {
    runtimeSnapshot.value = null
    instanceSkillCatalog.value = []
    return
  }
  if (!options.silent) {
    targetLoading.value = true
  }
  try {
    const [snapshot, catalog] = await Promise.all([
      desktopApi.cloud.listRuntimeSkills(normalizedInstanceId),
      desktopApi.cloud.listInstanceSkillCatalog(normalizedInstanceId),
    ])
    if (normalizeInstanceId(selectedInstanceId.value) !== normalizedInstanceId) return
    resetExpandedDescriptions()
    runtimeSnapshot.value = snapshot
    instanceSkillCatalog.value = catalog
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
      resetRuntimeState()
      return
    }

    const workspaces = workspaceMode.value
      ? []
      : await desktopApi.cloud.listRemoteWorkspaces()
    remoteWorkspaces.value = workspaces

    const nextTargetId = workspaceMode.value
      ? normalizeInstanceId(scopedWorkspace.value?.remoteInstanceId)
      : resolvePreferredTargetId(workspaces)
    selectedInstanceId.value = nextTargetId
    if (nextTargetId) {
      await loadTargetSkills(nextTargetId)
    } else {
      runtimeSnapshot.value = null
      instanceSkillCatalog.value = []
    }
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, skillsFeedback.loadFailed))
  } finally {
    ready.value = true
    loading.value = false
  }
}

async function refreshSkills() {
  await load()
}

function focusSearchInput() {
  nextTick(() => {
    searchInputRef.value?.focus()
  })
}

function handleSkillsSearchRequest(event: Event) {
  const detail = (event as CustomEvent<DesktopSkillsSearchRequestDetail>).detail
  activeView.value = 'catalog'
  selectedCategory.value = ''
  searchQuery.value = detail?.query || ''
  focusSearchInput()
}

function consumePendingSkillsSearchQuery() {
  try {
    const value = window.sessionStorage.getItem(pendingSkillsSearchStorageKey) || ''
    if (!value) return ''
    window.sessionStorage.removeItem(pendingSkillsSearchStorageKey)
    return value
  } catch {
    return ''
  }
}

function isLegacyEnvironmentBridgeError(detail: string) {
  return (
    detail.includes("No handler registered for 'desktop:cloud:diagnose-environment'") ||
    detail.includes('cloudManager.diagnoseRemoteEnvironment is not a function') ||
    detail.includes('桌面应用桥接已更新，请完全关闭并重新打开 desktop 后再试')
  )
}

function clearEnvironmentDiagnosis() {
  environmentDiagnosis.value = null
  environmentDiagnosisSkillName.value = ''
}

function openEnvironmentSettings() {
  if (workspaceMode.value && scopedWorkspace.value) {
    clearEnvironmentDiagnosis()
    void router.push(`/desktop/workspaces/${scopedWorkspace.value.workspaceId}/runtime`)
    return
  }
  clearEnvironmentDiagnosis()
  const normalizedInstanceId = normalizeInstanceId(selectedInstanceId.value)
  const targetWorkspace = remoteWorkspaces.value.find(
    (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === normalizedInstanceId,
  )?.workspace || null
  if (targetWorkspace?.workspaceId) {
    void router.push(`/desktop/workspaces/${targetWorkspace.workspaceId}/runtime`)
    return
  }
  void router.push('/desktop/workspaces?manage=1')
}

async function ensureSkillEnvironmentReady(item: RuntimeSkillCardEntry) {
  if (!selectedInstanceId.value) return false
  try {
    const diagnosis = await desktopApi.cloud.diagnoseRemoteEnvironment(selectedInstanceId.value, {
      skillId: item.catalogSkillId ?? null,
      skillSlug: item.slug,
    })
    if (!diagnosis.missingCapabilities.length && !diagnosis.unsupportedRequirements.length) {
      return true
    }
    environmentDiagnosis.value = diagnosis
    environmentDiagnosisSkillName.value = item.displayName
    return false
  } catch (error) {
    const detail = resolveDesktopFeedbackMessage(error, skillsFeedback.environmentCheckFailed)
    if (isLegacyEnvironmentBridgeError(detail)) {
      message.error(skillsFeedback.legacyElectron)
    } else {
      message.error(detail)
    }
    return false
  }
}

function handleRuntimeSkillsEnabled() {
  void loadTargetSkills(selectedInstanceId.value)
}

function stopRuntimeSkillPolling() {
  if (runtimeSkillPollTimer !== null) {
    window.clearInterval(runtimeSkillPollTimer)
    runtimeSkillPollTimer = null
  }
}

function startRuntimeSkillPolling() {
  stopRuntimeSkillPolling()
  const normalizedInstanceId = normalizeInstanceId(selectedInstanceId.value)
  if (!isLoggedIn.value || !normalizedInstanceId) return
  runtimeSkillPollTimer = window.setInterval(() => {
    if (loading.value || targetLoading.value) return
    void loadTargetSkills(normalizedInstanceId, { silent: true }).catch(() => {})
  }, runtimeSkillPollIntervalMs)
}

async function handleToggleEnabled(item: RuntimeSkillCardEntry) {
  if (!item.platformInstall) return
  const nextEnabled = !item.enabled
  if (nextEnabled) {
    const ready = await ensureSkillEnvironmentReady(item)
    if (!ready) return
  }
  togglingSkillKey.value = item.key
  try {
    await desktopApi.cloud.updateInstanceSkill(
      selectedInstanceId.value,
      item.platformInstall.skillId,
      { enabled: nextEnabled },
    )
    await loadTargetSkills(selectedInstanceId.value)
    message.success(nextEnabled ? skillsFeedback.toggleEnabledApplied : skillsFeedback.toggleDisabledApplied)
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, skillsFeedback.toggleFailed))
  } finally {
    togglingSkillKey.value = null
  }
}

async function handleInstallSkill(item: RuntimeSkillCardEntry) {
  if (item.platformInstall || item.enabled) return
  if (!runtimeSnapshot.value?.configLoaded) {
    message.warning(runtimeSnapshot.value?.configError || skillsFeedback.runtimeConfigNotReady)
    return
  }
  if (!selectedInstanceId.value) return
  const ready = await ensureSkillEnvironmentReady(item)
  if (!ready) return
  installingSkillKey.value = item.key
  try {
    await desktopApi.cloud.updateRuntimeSkill(selectedInstanceId.value, item.slug, {
      enabled: true,
    })
    await loadTargetSkills(selectedInstanceId.value)
    message.success(skillsFeedback.toggleEnabledApplied)
  } catch (error) {
    const detail = resolveDesktopFeedbackMessage(error, skillsFeedback.installFailed)
    if (detail.includes("No handler registered for 'desktop:cloud:update-runtime-skill'")) {
      message.error(skillsFeedback.legacyElectron)
    } else {
      message.error(detail)
    }
  } finally {
    installingSkillKey.value = null
  }
}

function openConfigModal(item: RuntimeSkillCardEntry) {
  if (!item.platformInstall) return
  editingSkill.value = item.platformInstall
  const nextConfig =
    item.config && Object.keys(item.config).length ? item.config : item.platformInstall.config || {}
  editingConfig.value = JSON.stringify(nextConfig, null, 2)
}

async function saveConfig() {
  if (!editingSkill.value) return
  let nextConfig: Record<string, unknown>
  try {
    nextConfig = JSON.parse(editingConfig.value || '{}')
  } catch {
    message.error(skillsFeedback.jsonParseFailed)
    return
  }

  savingConfigSkillId.value = editingSkill.value.id
  try {
    await desktopApi.cloud.updateInstanceSkill(selectedInstanceId.value, editingSkill.value.skillId, {
      config: nextConfig,
    })
    await loadTargetSkills(selectedInstanceId.value)
    message.success(skillsFeedback.configSaved)
    editingSkill.value = null
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, skillsFeedback.configSaveFailed))
  } finally {
    savingConfigSkillId.value = null
  }
}

function prepareUninstall(
  install: DesktopRemoteRuntimeSkillPlatformInstall,
  displayName: string,
) {
  uninstallingSkill.value = { displayName, install }
}

function openMismatchCleanup(item: RuntimeSkillMismatchCard) {
  prepareUninstall(item.platformInstall, item.displayName)
}

async function confirmUninstall() {
  if (!uninstallingSkill.value) return
  try {
    await desktopApi.cloud.uninstallSkill(
      selectedInstanceId.value,
      uninstallingSkill.value.install.skillId,
    )
    await loadTargetSkills(selectedInstanceId.value)
    message.success(skillsFeedback.platformRecordRemoved)
    uninstallingSkill.value = null
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, skillsFeedback.platformRecordRemoveFailed))
  }
}

watch(selectedInstanceId, async (value, oldValue) => {
  const normalized = normalizeInstanceId(value)
  if (!workspaceMode.value) {
    writeStoredTargetId(normalized)
  }
  if (!ready.value || normalized === normalizeInstanceId(oldValue)) return
  try {
    await loadTargetSkills(normalized)
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, skillsFeedback.loadInstanceFailed))
  }
})

watch([isLoggedIn, selectedInstanceId], () => {
  startRuntimeSkillPolling()
})

watch(
  () => scopedWorkspace.value?.remoteInstanceId || '',
  (value) => {
    const normalized = normalizeInstanceId(value)
    if (!workspaceMode.value || !normalized || normalizeInstanceId(selectedInstanceId.value) === normalized) {
      return
    }
    selectedInstanceId.value = normalized
  },
)

onMounted(() => {
  void load()
  unregisterCommands = desktopCommands.registerCommands([
    {
      id: 'skills.refresh-view',
      title: '刷新技能中心',
      description: '刷新远程实例技能快照',
      scope: 'route',
      defaultShortcut: 'F5',
      when: ({ routeName }) =>
        (routeName === 'DesktopSkills' || routeName === 'DesktopWorkspaceSkills')
        && Boolean(isLoggedIn.value),
      run: async () => {
        await refreshSkills()
      },
    },
    {
      id: 'skills.focus-search',
      title: '聚焦技能搜索',
      description: '聚焦技能中心搜索框',
      scope: 'route',
      when: ({ routeName }) =>
        routeName === 'DesktopSkills' || routeName === 'DesktopWorkspaceSkills',
      run: () => {
        focusSearchInput()
      },
    },
  ])
  window.addEventListener(DESKTOP_SKILLS_SEARCH_REQUEST, handleSkillsSearchRequest)
  const pendingQuery = consumePendingSkillsSearchQuery()
  if (pendingQuery) {
    handleSkillsSearchRequest(new CustomEvent<DesktopSkillsSearchRequestDetail>(
      DESKTOP_SKILLS_SEARCH_REQUEST,
      { detail: { query: pendingQuery } },
    ))
  }
})

onBeforeUnmount(() => {
  stopRuntimeSkillPolling()
  unregisterCommands?.()
  unregisterCommands = null
  window.removeEventListener(DESKTOP_SKILLS_SEARCH_REQUEST, handleSkillsSearchRequest)
})
</script>

<template>
  <div class="desktop-page">
    <section class="desktop-panel flex min-h-0 flex-1 overflow-hidden p-3">
      <div class="grid min-h-0 flex-1 gap-2 lg:grid-cols-[248px_minmax(0,1fr)]">
        <div class="desktop-panel-muted skills-overview-shell min-h-0 overflow-hidden px-3 py-2.5">
          <div class="desktop-scrollbar flex h-full min-h-0 flex-col gap-4 overflow-y-auto pr-1">
            <div class="min-w-0">
              <div class="desktop-section-title">技能中心</div>
              <div class="desktop-section-copy mt-1">
                技能中心会合并当前实例可发现的运行时技能目录；“已启用”分类只展示当前
                agent 配置中 <code>enabled</code> 的技能。
              </div>
              <div v-if="!isLoggedIn" class="mt-3 flex flex-wrap gap-2">
                <NButton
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
                v-for="view in viewOptions"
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
                  <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">
                    当前 agent：{{ currentAgentId }}
                  </div>
                </div>
                <div
                  v-if="runtimeSnapshot"
                  class="rounded-2xl bg-slate-50 px-3 py-3 text-xs leading-6 text-[var(--desktop-muted)]"
                >
                  <div>发现目录：{{ runtimeRootDisplay }}</div>
                  <div v-if="runtimeSnapshot.configPath">激活配置：{{ runtimeSnapshot.configPath }}</div>
                </div>
              </div>
              <div v-else class="mt-3 text-sm leading-7 text-[var(--desktop-muted)]">
                选择一个远程实例后，技能中心会直接读取该实例当前可发现的运行时技能目录和
                agent 启用状态。
              </div>

              <NSelect
                v-if="!workspaceMode"
                v-model:value="selectedInstanceId"
                class="mt-3"
                :options="workspaceOptions"
                :disabled="!workspaceOptions.length"
                placeholder="选择远程实例"
              />

              <div class="mt-4 grid grid-cols-2 gap-2">
                <div class="skills-side-stat">
                  <div class="skills-side-stat-label">Catalog</div>
                  <div class="skills-side-stat-value">{{ runtimeSkillCount }}</div>
                </div>
                <div class="skills-side-stat">
                  <div class="skills-side-stat-label">已启用</div>
                  <div class="skills-side-stat-value">{{ installedSkillCount }}</div>
                </div>
                <div class="skills-side-stat">
                  <div class="skills-side-stat-label">未启用</div>
                  <div class="skills-side-stat-value">{{ uninstalledSkillCount }}</div>
                </div>
                <div class="skills-side-stat">
                  <div class="skills-side-stat-label">Mismatch</div>
                  <div class="skills-side-stat-value">{{ mismatchCount }}</div>
                </div>
              </div>

 
              <div
                v-if="runtimeSnapshot && !runtimeSnapshot.rootExists"
                class="mt-3 rounded-2xl bg-rose-50 px-3 py-3 text-xs leading-6 text-rose-900"
              >
                当前实例没有可用的运行时技能目录：<code>{{ runtimeRootDisplay }}</code>。
              </div>
              <div
                v-if="runtimeSnapshot && !runtimeSnapshot.configLoaded"
                class="mt-3 rounded-2xl bg-amber-50 px-3 py-3 text-xs leading-6 text-amber-900"
              >
                当前配置启用状态读取失败：{{ runtimeSnapshot.configError || 'openclaw.json 未就绪' }}。
              </div>
              <div
                v-if="mismatchCount"
                class="mt-3 rounded-2xl bg-rose-50 px-3 py-3 text-xs leading-6 text-rose-900"
              >
                检测到 {{ mismatchCount }} 个异常项，具体信息为失配。
              </div>
            </div>
          </div>
        </div>

        <div class="desktop-panel-strong skills-list-shell min-h-0 min-w-0 overflow-hidden">
          <div class="flex h-full min-h-0 flex-col">
            <div class="skills-list-header">
              <div>
                <div class="flex flex-wrap items-center gap-2">
                  <div class="text-[15px] font-semibold text-slate-900">{{ currentViewHeading }}</div>
                  <NTag v-if="selectedWorkspaceSummary" size="small" :bordered="false">
                    Agent {{ currentAgentId }}
                  </NTag>
                  <NTag v-if="selectedWorkspaceSummary" size="small" :bordered="false">
                    {{ currentViewCount }} 项
                  </NTag>
                </div>
                <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">
                  {{ currentViewDescription }}
                </div>
              </div>

              <div class="skills-list-toolbar">
                <div class="flex justify-end gap-2">
                  <NButton
                    size="small"
                    secondary
                    :loading="loading || targetLoading"
                    :disabled="!selectedWorkspaceSummary"
                    @click="refreshSkills"
                  >
                    刷新
                  </NButton>
                </div>
                <div class="grid gap-2 md:grid-cols-[minmax(0,1fr)_9rem]">
                  <NInput
                    ref="searchInputRef"
                    v-model:value="searchQuery"
                    clearable
                    placeholder="搜索技能名、slug、描述、Skill ID"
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
                  <div class="desktop-panel-muted max-w-[520px] px-5 py-6 text-center">
                    <div class="desktop-kicker">Skills</div>
                    <div class="mt-2 text-[18px] font-semibold text-slate-900">{{ skillsFeedback.loginTitle }}</div>
                    <div class="mt-2 text-sm leading-7 text-[var(--desktop-muted)]">
                      {{ skillsFeedback.loginDescription }}
                    </div>
                    <NButton class="mt-5" type="primary" strong @click="router.push('/desktop/login')">
                      {{ skillsFeedback.loginAction }}
                    </NButton>
                  </div>
                </div>

                <div v-else class="min-h-full pr-1 pb-4">
                  <div v-if="filteredMismatches.length" class="mb-4 flex flex-col gap-3">
                    <div class="rounded-2xl bg-rose-50 px-4 py-3 text-sm leading-7 text-rose-900">
                      以下异常项的具体信息为失配：平台存在安装记录，但当前实例的运行时技能目录
                      中找不到对应目录。
                    </div>
                    <article
                      v-for="item in filteredMismatches"
                      :key="item.key"
                      class="skills-card skills-card-mismatch"
                    >
                      <div class="flex flex-wrap items-start justify-between gap-4">
                        <div class="min-w-0 flex-1">
                          <div class="flex flex-wrap items-center gap-2">
                            <DesktopOverflowTooltip
                              class="truncate text-[15px] font-semibold text-slate-900"
                              :content="item.displayName"
                            >
                              {{ item.displayName }}
                            </DesktopOverflowTooltip>
                            <NTag size="small" type="error">失配</NTag>
                            <NTag v-if="item.category" size="small" :bordered="false">
                              {{ categoryLabel[item.category] ?? item.category }}
                            </NTag>
                            <NTag v-if="item.enabled" size="small" type="warning">
                              agent 配置仍标记启用
                            </NTag>
                          </div>

                          <div class="mt-2 text-sm leading-7 text-[var(--desktop-muted)]">
                            {{ item.reason }}
                          </div>

                          <div class="mt-3 flex flex-wrap gap-2 text-xs text-[var(--desktop-soft)]">
                            <span>Slug {{ item.slug }}</span>
                            <span>Skill ID {{ item.skillId }}</span>
                            <span>平台记录 {{ formatDateTime(item.installedAt) }}</span>
                            <span v-if="item.lastSyncedAt">
                              最近同步 {{ formatDateTime(item.lastSyncedAt) }}
                            </span>
                          </div>

                          <div
                            v-if="item.lastError"
                            class="mt-3 rounded-2xl bg-rose-50 px-3 py-3 text-xs leading-6 text-rose-900"
                          >
                            {{ item.lastError }}
                          </div>
                        </div>

                        <div class="flex min-w-[200px] flex-col items-end gap-3">
                          <div
                            class="max-w-[240px] rounded-2xl bg-rose-50 px-3 py-3 text-xs leading-6 text-rose-900"
                          >
                            具体信息：失配。平台安装记录存在，但当前运行时技能目录中不存在该技能目录。
                          </div>
                          <NButton
                            size="small"
                            type="error"
                            ghost
                            :disabled="item.isBuiltin"
                            @click="openMismatchCleanup(item)"
                          >
                            移除记录
                          </NButton>
                        </div>
                      </div>
                    </article>
                  </div>

                  <NEmpty
                    v-if="currentViewEntries.length === 0 && filteredMismatches.length === 0"
                    class="mt-14"
                    :description="unifiedCurrentViewEmptyDescription"
                  />

                  <div
                    v-else
                    :class="[
                      'skills-card-collection',
                      activeView === 'installed'
                        ? 'skills-card-collection-list'
                        : 'skills-card-collection-grid',
                    ]"
                  >
                    <article
                      v-for="item in currentViewEntries"
                      :key="item.key"
                      class="skills-card"
                    >
                      <div
                        class="skills-card-layout"
                        :class="{ 'skills-card-layout-stacked': activeView !== 'installed' }"
                      >
                        <div class="skills-card-main">
                          <div class="pt-0.5 text-[30px] leading-none">
                            {{ categoryEmoji[item.category] ?? '📦' }}
                          </div>
                          <div class="skills-card-content">
                            <div class="flex flex-wrap items-center gap-2">
                              <DesktopOverflowTooltip
                                class="truncate text-[15px] font-semibold text-slate-900"
                                :content="item.displayName"
                              >
                                {{ item.displayName }}
                              </DesktopOverflowTooltip>
                              <NTag
                                size="small"
                                :type="item.enabled ? 'success' : 'default'"
                              >
                                {{ item.enabled ? '已启用' : '未启用' }}
                              </NTag>
                              <NTag v-if="item.category" size="small" :bordered="false">
                                {{ categoryLabel[item.category] ?? item.category }}
                              </NTag>
                              <NTag size="small" :bordered="false">
                                {{ runtimeScopeLabel[item.scope] ?? item.scope }}
                              </NTag>
                              <NTag
                                v-if="item.installState"
                                size="small"
                                :type="installStateTagType[item.installState] ?? 'default'"
                                :bordered="false"
                              >
                                {{ installStateLabel[item.installState] ?? item.installState }}
                              </NTag>
                              <NTag
                                v-if="item.runtimeStatus"
                                size="small"
                                :type="runtimeTagType[item.runtimeStatus] ?? 'default'"
                              >
                                {{ runtimeLabel[item.runtimeStatus] ?? item.runtimeStatus }}
                              </NTag>
                              <NTag v-if="item.isBuiltin" size="small" type="info">内置</NTag>
                            </div>

                            <div class="skills-card-description-shell">
                              <div
                                class="skills-card-description"
                                :class="{
                                  'skills-card-description-clamped': !isDescriptionExpanded(item.key),
                                  'skills-card-description-expanded': isDescriptionExpanded(item.key),
                                }"
                              >
                                {{ item.description || '暂无描述' }}
                              </div>
                              <button
                                v-if="shouldShowDescriptionToggle(item.description)"
                                type="button"
                                class="skills-card-expand-button"
                                @click="toggleDescription(item.key)"
                              >
                                {{ isDescriptionExpanded(item.key) ? '收起' : '查看更多内容' }}
                              </button>
                            </div>

                            <div class="skills-card-meta-grid">
                              <div class="skills-card-meta-item">
                                <div class="skills-card-meta-label">平台状态</div>
                                <div class="skills-card-meta-value">{{ resolvePlatformStatus(item) }}</div>
                              </div>
                              <div class="skills-card-meta-item">
                                <div class="skills-card-meta-label">版本</div>
                                <div class="skills-card-meta-value">v{{ resolveSkillVersion(item) }}</div>
                              </div>
                            </div>

                            <div class="skills-card-path">
                              <span class="skills-card-meta-label">目录</span>
                              <div class="skills-card-path-value">{{ item.path }}</div>
                            </div>

                            <div
                              v-if="item.managementHint"
                              class="skills-card-message skills-card-message-warning"
                            >
                              {{ item.managementHint }}
                            </div>

                            <div
                              v-if="item.lastError"
                              class="skills-card-message skills-card-message-error"
                            >
                              {{ item.lastError }}
                            </div>

                            <template v-if="!item.platformInstall && !item.enabled">
                              <div
                                v-if="item.installDisabledReason"
                                class="skills-card-callout rounded-2xl bg-amber-50 px-3 py-3 text-xs leading-6 text-amber-900"
                              >
                                {{ item.installDisabledReason }}
                              </div>
                              <div class="skills-card-inline-actions">
                                <NButton
                                  size="small"
                                  type="primary"
                                  strong
                                  :loading="installingSkillKey === item.key"
                                  @click="handleInstallSkill(item)"
                                >
                                  检查并启用
                                </NButton>
                              </div>
                            </template>
                          </div>
                        </div>

                        <div
                          v-if="item.platformInstall"
                          class="skills-card-actions"
                          :class="{ 'skills-card-actions-stacked': activeView !== 'installed' }"
                        >
                          <template v-if="item.platformInstall">
                            <div class="flex items-center gap-2">
                              <span class="text-xs text-[var(--desktop-muted)]">配置中启用</span>
                              <NSwitch
                                :value="item.enabled"
                                size="small"
                                :loading="togglingSkillKey === item.key"
                                @update:value="handleToggleEnabled(item)"
                              />
                            </div>
                            <div
                              class="skills-card-action-row"
                              :class="{ 'skills-card-action-row-stacked': activeView !== 'installed' }"
                            >
                              <NButton size="small" secondary @click="openConfigModal(item)">配置</NButton>
                              <NButton
                                size="small"
                                type="error"
                                ghost
                                :disabled="item.isBuiltin"
                                @click="prepareUninstall(item.platformInstall, item.displayName)"
                              >
                                移除记录
                              </NButton>
                            </div>
                          </template>
                        </div>
                      </div>
                    </article>
                  </div>
                </div>
              </NSpin>
            </div>
          </div>
        </div>
      </div>
    </section>

    <NModal
      :show="!!environmentDiagnosis"
      preset="card"
      title="技能依赖需要先修复环境"
      :style="{ width: '760px', maxWidth: 'calc(100vw - 32px)' }"
      @update:show="(value) => { if (!value) clearEnvironmentDiagnosis() }"
    >
      <div class="text-sm leading-7 text-[var(--desktop-muted)]">
        {{ environmentDiagnosisSkillName || environmentDiagnosis?.skillDisplayName || '当前技能' }}
        在当前实例上缺少必要运行依赖。先补齐环境，再回到技能中心继续启用。
      </div>

      <div v-if="environmentDiagnosis?.missingCapabilities.length" class="mt-4 grid gap-3">
        <div class="text-sm font-semibold text-[var(--desktop-text)]">缺失项</div>
        <article
          v-for="item in environmentDiagnosis?.missingCapabilities || []"
          :key="`${item.requirementType}:${item.key}`"
          class="rounded-2xl border border-[var(--desktop-chip-border)] bg-[var(--desktop-panel-soft)] px-4 py-3"
        >
          <div class="flex flex-wrap items-center gap-2">
            <div class="text-sm font-medium text-[var(--desktop-text)]">{{ item.label }}</div>
            <NTag size="small" :type="item.supported ? 'success' : 'warning'" :bordered="false">
              {{ item.supported ? '支持自动修复' : '需人工处理' }}
            </NTag>
            <NTag size="small" :bordered="false">{{ item.requirementType }}</NTag>
          </div>
          <div class="mt-2 text-xs leading-6 text-[var(--desktop-muted)]">{{ item.message }}</div>
          <div v-if="item.requiredValues.length" class="mt-2 flex flex-wrap gap-2 text-[11px] text-[var(--desktop-soft)]">
            <span v-for="value in item.requiredValues" :key="value" class="skills-meta-chip">{{ value }}</span>
          </div>
        </article>
      </div>

      <div v-if="environmentDiagnosis?.unsupportedRequirements.length" class="mt-4 rounded-2xl bg-rose-50 px-4 py-4 text-sm leading-7 text-rose-900">
        <div class="font-semibold">当前环境不兼容项</div>
        <ul class="mt-2 list-disc space-y-1 pl-5 text-xs leading-6">
          <li v-for="item in environmentDiagnosis?.unsupportedRequirements || []" :key="item">
            {{ item }}
          </li>
        </ul>
      </div>

      <div v-if="environmentDiagnosis?.recommendedRecipes.length" class="mt-4 rounded-2xl bg-slate-50 px-4 py-4 text-sm leading-7 text-[var(--desktop-muted)]">
        <div class="font-semibold text-[var(--desktop-text)]">建议修复动作</div>
        <div class="mt-2 flex flex-wrap gap-2">
          <NTag v-for="recipe in environmentDiagnosis?.recommendedRecipes || []" :key="recipe.recipeKey" size="small" type="info" :bordered="false">
            {{ recipe.label }}
          </NTag>
        </div>
      </div>

      <div v-if="environmentDiagnosis?.notes.length" class="mt-4 rounded-2xl bg-amber-50 px-4 py-4 text-xs leading-6 text-amber-900">
        <div v-for="note in environmentDiagnosis?.notes || []" :key="note">{{ note }}</div>
      </div>

      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="clearEnvironmentDiagnosis">稍后再说</NButton>
          <NButton type="primary" strong @click="openEnvironmentSettings">去环境配置</NButton>
        </div>
      </template>
    </NModal>

    <NModal
      :show="!!editingSkill"
      preset="card"
      title="技能配置（JSON）"
      :style="{ width: '680px', maxWidth: 'calc(100vw - 32px)' }"
      @update:show="(value) => { if (!value) editingSkill = null }"
    >
      <div class="text-sm leading-7 text-[var(--desktop-muted)]">
        配置会写回当前实例的平台技能记录，并由 agent 在后续同步时应用到运行时。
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

    <DesktopRuntimeSkillEnableDialog
      v-model:show="showRuntimeSkillEnableDialog"
      :instance-id="selectedInstanceId"
      :target-name="selectedWorkspaceSummary?.workspace.name ?? ''"
      @enabled="handleRuntimeSkillsEnabled"
    />

    <DesktopConfirmModal
      :show="!!uninstallingSkill"
      title="移除技能记录"
      :message="
        uninstallingSkill
          ? `这会移除 ${uninstallingSkill.displayName} 在当前实例的平台安装记录，并让 agent 后续停用它。运行时技能目录中的文件不会被技能中心自动删除。`
          : ''
      "
      confirm-text="确认移除"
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
  min-height: 52px;
  flex-direction: column;
  align-items: flex-start;
  border: 1px solid var(--desktop-chip-border);
  background: var(--desktop-chip-bg);
  border-radius: 10px;
  padding: 8px 9px;
  color: var(--desktop-muted);
  transition:
    border-color 0.18s ease,
    background 0.18s ease,
    color 0.18s ease;
}

.skills-view-tab:hover {
  border-color: var(--desktop-chip-hover-border);
  background: var(--desktop-chip-hover-bg);
  color: var(--desktop-brand-strong);
}

.skills-view-tab-active {
  border-color: color-mix(in srgb, var(--desktop-brand) 28%, transparent);
  background: color-mix(in srgb, var(--desktop-brand-soft) 74%, var(--desktop-panel));
  color: var(--desktop-brand-strong);
}

.skills-target-merged {
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel);
  border-radius: 12px;
  padding: 12px;
}

.skills-list-shell {
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: var(--desktop-panel);
}

.skills-list-header {
  display: grid;
  gap: 8px;
  padding: 10px 12px 8px;
  border-bottom: 1px solid var(--desktop-border);
}

.skills-list-toolbar {
  display: grid;
  gap: 8px;
}

.skills-list-body {
  display: flex;
  flex: 1;
  min-height: 0;
  min-width: 0;
  flex-direction: column;
  padding: 10px 12px 12px;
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

.skills-card-collection {
  align-items: stretch;
}

.skills-card-collection-grid {
  display: grid;
  gap: 8px;
  grid-template-columns: minmax(0, 1fr);
}

.skills-card-collection-list {
  display: grid;
  gap: 8px;
  grid-template-columns: minmax(0, 1fr);
}

.skills-card {
  display: flex;
  height: 100%;
  min-width: 0;
  min-height: 0;
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel);
  border-radius: 12px;
  padding: 10px 12px;
  overflow: hidden;
}

.skills-card-mismatch {
  border-color: rgba(244, 63, 94, 0.18);
  background: color-mix(in srgb, rgb(255 241 242) 78%, var(--desktop-panel));
}

.skills-card-layout {
  display: grid;
  height: 100%;
  align-items: flex-start;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 10px;
}

.skills-card-layout-stacked {
  grid-template-columns: minmax(0, 1fr) auto;
}

.skills-card-main {
  display: flex;
  min-width: 0;
  min-height: 0;
  flex: 1 1 auto;
  align-items: flex-start;
  gap: 8px;
}

.skills-card-content {
  display: flex;
  min-width: 0;
  min-height: 0;
  flex: 1 1 auto;
  flex-direction: column;
}

.skills-card-description-shell {
  margin-top: 8px;
  min-height: 0;
}

.skills-card-description {
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.6;
  min-height: 0;
}

.skills-card-description-clamped {
  display: -webkit-box;
  overflow: hidden;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
}

.skills-card-description-expanded {
  max-height: 124px;
  overflow-y: auto;
  padding-right: 4px;
}

.skills-card-expand-button {
  margin-top: 6px;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--desktop-brand-strong);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.5;
  cursor: pointer;
}

.skills-card-expand-button:hover {
  text-decoration: underline;
}

.skills-card-meta-grid {
  display: grid;
  gap: 8px;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin-top: 8px;
}

.skills-card-meta-item {
  min-width: 0;
  border: 1px solid var(--desktop-chip-border);
  background: var(--desktop-panel-muted-bg);
  border-radius: 10px;
  padding: 7px 8px;
}

.skills-card-meta-label {
  color: var(--desktop-soft);
  font-size: 10px;
  letter-spacing: 0.12em;
  text-transform: uppercase;
}

.skills-card-meta-value {
  margin-top: 4px;
  overflow: hidden;
  color: var(--desktop-text);
  font-size: 12px;
  line-height: 1.55;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.skills-card-path,
.skills-card-inline-meta {
  min-width: 0;
  margin-top: 8px;
  border: 1px solid var(--desktop-chip-border);
  background: var(--desktop-panel-muted-bg);
  border-radius: 10px;
  padding: 8px 9px;
}

.skills-card-path-value,
.skills-card-inline-value {
  margin-top: 4px;
  overflow: hidden;
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.6;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.skills-card-message {
  margin-top: 8px;
  border-radius: 10px;
  padding: 8px 10px;
  font-size: 12px;
  line-height: 1.55;
}

.skills-card-message-warning {
  background: rgb(255 251 235);
  color: rgb(146 64 14);
}

.skills-card-message-error {
  background: rgb(255 241 242);
  color: rgb(159 18 57);
}

.skills-card-inline-actions {
  display: flex;
  justify-content: flex-start;
  margin-top: auto;
  padding-top: 8px;
}

.skills-card-actions {
  display: flex;
  min-width: 168px;
  flex: 0 0 auto;
  flex-direction: column;
  align-items: flex-end;
  justify-content: flex-start;
  gap: 8px;
}

.skills-card-actions-stacked {
  width: 100%;
  min-width: 0;
  align-items: flex-start;
  min-height: auto;
}

.skills-card-action-row {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 6px;
}

.skills-card-action-row-stacked {
  justify-content: flex-start;
}

.skills-card-callout {
  margin-top: 12px;
  max-width: none;
}

.skills-card-callout-stacked {
  width: 100%;
  max-width: none;
}

.skills-side-stat {
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel);
  border-radius: 10px;
  padding: 8px 9px;
}

.skills-side-stat-label {
  font-size: 11px;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.skills-side-stat-value {
  margin-top: 4px;
  font-size: 16px;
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
  padding: 3px 8px;
  color: var(--desktop-muted);
  font-size: 11px;
  line-height: 1.4;
}

@media (min-width: 1100px) {
  .skills-list-header {
    grid-template-columns: minmax(0, 1fr) minmax(260px, 340px);
    align-items: end;
  }
}

@media (max-width: 960px) {
  .skills-card-layout {
    grid-template-columns: minmax(0, 1fr);
  }

  .skills-card-actions {
    width: 100%;
    min-width: 0;
    min-height: auto;
    padding-left: 0;
    align-items: flex-start;
  }

  .skills-card-action-row {
    justify-content: flex-start;
  }
}

@media (max-width: 720px) {
  .skills-card-meta-grid {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
