<script setup lang="ts">
import { computed, inject, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NEmpty, NInput, NPagination, NSelect, NSpin, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { desktopFeedbackCopy, resolveDesktopFeedbackMessage } from '../copy/feedback'
import { useDesktopCommands } from '../commands/command-context'
import {
  DESKTOP_SKILLS_SEARCH_REQUEST,
  type DesktopSkillsSearchRequestDetail,
} from '../commands/command-events'
import DesktopIcon from '../components/DesktopIcon.vue'
import DesktopSkillDetailDrawer from '../components/DesktopSkillDetailDrawer.vue'
import DesktopSkillsCenterRow from '../components/DesktopSkillsCenterRow.vue'
import type {
  DesktopCloudSession,
  DesktopOpenClawSecretEnvItem,
  DesktopOpenClawSecretEnvResponse,
  DesktopRemoteInstanceSkillCatalogItem,
  DesktopRemoteRuntimeSkillList,
  DesktopRemoteRuntimeSkillPlatformInstall,
  DesktopRemoteWorkspaceSummary,
  DesktopSkillHomeCatalogItem,
  DesktopSkillHomeSkillDetail,
} from '../types'
import {
  DesktopWorkspaceContextKey,
  type DesktopWorkspaceContextValue,
} from '../workspace/context'
import {
  aggregateRuntimeSkillsBySlug,
  collectSkillCredentialEnvKeys,
  mergeStoreSkillsWithInstalledState,
  resolveSkillCredentialFields,
} from '../skills/skills-center-model.mjs'

type SkillsCenterView = 'installed' | 'store'

interface SkillsListRowItem {
  key: string
  kind: SkillsCenterView
  slug: string
  namespace: string
  name: string
  displayName: string
  description: string
  tags: string[]
  category: string
  latestVersion: string | null
  updatedAt: string | null
  installed: boolean
  paths: string[]
  pathCount: number
  primaryPath: string | null
  scopes: string[]
  downloadUrl: string | null
  author: string | null
  homepage: string | null
  compatible: boolean
  missingEnv: string[]
  missingBins: string[]
  requiresEnv: string[]
  requiresBins: string[]
  osBlocked: boolean
  canInstall: boolean
  canUninstall: boolean
  platformInstall: DesktopRemoteRuntimeSkillPlatformInstall | null
}

const runtimeSkillPollIntervalMs = 60_000
const SKILLS_PAGE_SIZE = 12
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

const viewOptions: Array<{ key: SkillsCenterView; label: string; description: string }> = [
  {
    key: 'installed',
    label: '已安装',
    description: '当前实例运行时可读取到的技能',
  },
  {
    key: 'store',
    label: 'Skill 商店',
    description: '来自 skill-home 的目录缓存',
  },
]

const loading = ref(true)
const targetLoading = ref(false)
const storeLoading = ref(false)
const storeRefreshing = ref(false)
const ready = ref(false)
const session = ref<DesktopCloudSession | null>(null)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const runtimeSnapshot = ref<DesktopRemoteRuntimeSkillList | null>(null)
const instanceSkillCatalog = ref<DesktopRemoteInstanceSkillCatalogItem[]>([])
const storeCatalog = ref<DesktopSkillHomeCatalogItem[]>([])
const storeCheckedAt = ref<string | null>(null)
const activeView = ref<SkillsCenterView>('installed')
const skillsPage = ref(1)
const selectedInstanceId = ref('')
const searchQuery = ref('')
const selectedCategory = ref('')
const searchInputRef = ref<{ focus: () => void } | null>(null)
const detailVisible = ref(false)
const detailRow = ref<SkillsListRowItem | null>(null)
const detailData = ref<DesktopSkillHomeSkillDetail | null>(null)
const detailLoading = ref(false)
const envItems = ref<DesktopOpenClawSecretEnvItem[]>([])
const envDrafts = ref<Record<string, string>>({})
const envSavingKey = ref<string | null>(null)
const installingSlug = ref<string | null>(null)
const uninstallingSlug = ref<string | null>(null)
let unregisterCommands: (() => void) | null = null
let runtimeSkillPollTimer: ReturnType<typeof window.setInterval> | null = null
let detailRequestToken = 0

const detailCredentialFields = computed(() =>
  resolveSkillCredentialFields(detailRow.value, detailData.value),
)

const isLoggedIn = computed(() => Boolean(session.value?.loggedIn))
const selectedServerOrigin = computed(
  () => String(session.value?.serverUrl || scopedWorkspace.value?.serverOrigin || '').trim(),
)

function normalizeInstanceId(value: string | null | undefined) {
  return String(value || '')
    .trim()
    .replace(/^urn:uuid:/i, '')
    .replace(/^\$+/, '')
}

function parseSkillSlug(value: string | null | undefined) {
  const raw = String(value || '').trim().replace(/^@+/, '')
  const [namespace, name] = raw.split('/', 2)
  return {
    namespace: namespace || '',
    name: name || '',
  }
}

function readOsBlocked(item: DesktopRemoteInstanceSkillCatalogItem | null | undefined) {
  return Boolean(((item as Record<string, unknown> | null | undefined) || null)?.['os' + 'M' + 'ismatch'])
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

function matchesSearch(item: SkillsListRowItem, query: string) {
  const normalized = query.trim().toLowerCase()
  if (!normalized) return true
  return [
    item.displayName,
    item.slug,
    item.description,
    item.author || '',
    ...item.tags,
  ].some((value) => String(value || '').toLowerCase().includes(normalized))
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

function focusSearchInput() {
  nextTick(() => {
    searchInputRef.value?.focus()
  })
}

function handleSkillsSearchRequest(event: Event) {
  const detail = (event as CustomEvent<DesktopSkillsSearchRequestDetail>).detail
  activeView.value = 'store'
  searchQuery.value = detail?.query || ''
  focusSearchInput()
}

function resetEnvDrafts() {
  envDrafts.value = {}
}

function clearEnvDraft(key: string) {
  if (!key || !(key in envDrafts.value)) return
  const nextDrafts = { ...envDrafts.value }
  delete nextDrafts[key]
  envDrafts.value = nextDrafts
}

function updateEnvDraft(payload: { key: string; value: string }) {
  if (!payload?.key) return
  envDrafts.value = {
    ...envDrafts.value,
    [payload.key]: payload.value,
  }
}

function showSecretEnvSaveFeedback(
  response: DesktopOpenClawSecretEnvResponse,
  actionLabel: '保存' | '清空',
) {
  if (response.runtimeApplied) {
    message.success(`环境变量已${actionLabel}，并已应用到运行中实例。`)
    return
  }
  if (response.remoteSynced) {
    message.success(`环境变量已${actionLabel}，将在实例下次启动时生效。`)
    return
  }
  if (response.remoteSyncError) {
    message.warning(`环境变量已${actionLabel}，但远端同步失败：${response.remoteSyncError}`)
    return
  }
  message.success(`环境变量已${actionLabel}。`)
}

const selectedWorkspaceSummary = computed(() => {
  const normalizedInstanceId = normalizeInstanceId(selectedInstanceId.value)
  if (!normalizedInstanceId) return null
  return (
    remoteWorkspaces.value.find(
      (summary) => normalizeInstanceId(summary.workspace.remoteInstanceId) === normalizedInstanceId,
    ) || null
  )
})

const currentWorkspaceName = computed(
  () => selectedWorkspaceSummary.value?.workspace.name || scopedWorkspace.value?.name || '未选择实例',
)

const workspaceOptions = computed(() =>
  remoteWorkspaces.value
    .filter((summary) => normalizeInstanceId(summary.workspace.remoteInstanceId))
    .map((summary) => ({
      label: summary.workspace.name,
      value: normalizeInstanceId(summary.workspace.remoteInstanceId),
    })),
)

const compatibilityBySlug = computed(() => {
  const bySlug = new Map<string, DesktopRemoteInstanceSkillCatalogItem>()
  for (const item of instanceSkillCatalog.value) {
    if (item?.skill?.slug) {
      bySlug.set(item.skill.slug, item)
    }
  }
  return bySlug
})

const installedBySlug = computed(() => {
  const rows = new Map<string, SkillsListRowItem>()
  for (const item of aggregateRuntimeSkillsBySlug(runtimeSnapshot.value?.entries || [])) {
    const parsed = parseSkillSlug(item.slug)
    const compatibility = compatibilityBySlug.value.get(item.slug)
    const displayName =
      compatibility?.skill.displayName
      || item.displayName
      || parsed.name
      || item.slug
    rows.set(item.slug, {
      key: `installed:${item.slug}`,
      kind: 'installed',
      slug: item.slug,
      namespace: parsed.namespace,
      name: parsed.name,
      displayName,
      description: compatibility?.skill.description || item.description || '',
      tags: compatibility?.skill.tags || [],
      category: compatibility?.skill.category || '',
      latestVersion:
        compatibility?.latestApprovedRelease?.version
        || compatibility?.skill.latestApprovedVersion
        || compatibility?.skill.version
        || null,
      updatedAt: item.updatedAt || null,
      installed: true,
      paths: item.paths,
      pathCount: item.pathCount,
      primaryPath: item.paths[0] || null,
      scopes: item.scopes,
      downloadUrl: null,
      author: null,
      homepage: null,
      compatible: compatibility?.compatible ?? true,
      missingEnv: compatibility?.missingEnv || [],
      missingBins: compatibility?.missingBins || [],
      requiresEnv: compatibility?.skill.requiresEnv || [],
      requiresBins: compatibility?.skill.requiresBins || [],
      osBlocked: readOsBlocked(compatibility),
      canInstall: false,
      canUninstall: item.canUninstall,
      platformInstall: item.platformInstall || null,
    })
  }
  return rows
})

const installedRows = computed(() =>
  [...installedBySlug.value.values()].sort((left, right) =>
    left.displayName.localeCompare(right.displayName, 'zh-CN'),
  ),
)

const storeRows = computed(() => {
  const merged = mergeStoreSkillsWithInstalledState(
    storeCatalog.value,
    new Set(installedBySlug.value.keys()),
  )
  return merged.map((item) => {
    const compatibility = compatibilityBySlug.value.get(item.slug)
    const installed = installedBySlug.value.get(item.slug)
    return {
      key: `store:${item.slug}`,
      kind: 'store' as const,
      slug: item.slug,
      namespace: item.namespace,
      name: item.name,
      displayName: item.displayName || item.name || item.slug,
      description: item.description || compatibility?.skill.description || '',
      tags: item.tags || compatibility?.skill.tags || [],
      category: compatibility?.skill.category || '',
      latestVersion:
        item.latestVersion
        || compatibility?.latestApprovedRelease?.version
        || compatibility?.skill.latestApprovedVersion
        || compatibility?.skill.version
        || null,
      updatedAt: item.updatedAt || null,
      installed: Boolean(item.installed),
      paths: installed?.paths || [],
      pathCount: installed?.pathCount || 0,
      primaryPath: installed?.primaryPath || null,
      scopes: installed?.scopes || [],
      downloadUrl: item.downloadUrl || null,
      author: item.author || null,
      homepage: item.homepage || null,
      compatible: compatibility?.compatible ?? true,
      missingEnv: compatibility?.missingEnv || [],
      missingBins: compatibility?.missingBins || [],
      requiresEnv: compatibility?.skill.requiresEnv || [],
      requiresBins: compatibility?.skill.requiresBins || [],
      osBlocked: readOsBlocked(compatibility),
      canInstall: Boolean(item.downloadUrl) && !item.installed,
      canUninstall: installed?.canUninstall || false,
      platformInstall: installed?.platformInstall || null,
    }
  })
})

const categoryOptions = computed(() => {
  const categories = new Set<string>()
  for (const item of [...installedRows.value, ...storeRows.value]) {
    if (item.category) categories.add(item.category)
  }
  return [
    { label: '全部分类', value: '' },
    ...[...categories].sort((left, right) => left.localeCompare(right, 'zh-CN')).map((value) => ({
      label: value,
      value,
    })),
  ]
})

const filteredRows = computed(() => {
  const source = activeView.value === 'installed' ? installedRows.value : storeRows.value
  return source.filter((item) => {
    if (selectedCategory.value && item.category !== selectedCategory.value) return false
    return matchesSearch(item, searchQuery.value)
  })
})

const skillsPageCount = computed(() => Math.max(1, Math.ceil(filteredRows.value.length / SKILLS_PAGE_SIZE)))

const visibleRows = computed(() => {
  const start = (skillsPage.value - 1) * SKILLS_PAGE_SIZE
  return filteredRows.value.slice(start, start + SKILLS_PAGE_SIZE)
})

const skillsResultsCopy = computed(() => {
  if (!filteredRows.value.length) return '暂无可展示技能'
  const start = (skillsPage.value - 1) * SKILLS_PAGE_SIZE + 1
  const end = Math.min(filteredRows.value.length, skillsPage.value * SKILLS_PAGE_SIZE)
  return `显示第 ${start}-${end} 条，共 ${filteredRows.value.length} 条`
})

const listTitle = computed(() => {
  return activeView.value === 'installed' ? '已安装' : 'Skill 商店'
})

const listDescription = computed(() => {
  if (activeView.value === 'installed') {
    if (!selectedInstanceId.value) return '先选择一个远程实例，再查看当前运行时技能。'
    return `来自 ${currentWorkspaceName.value} 的运行时技能视图`
  }
  return storeCheckedAt.value
    ? `本地缓存已就绪，最近检查于 ${new Date(storeCheckedAt.value).toLocaleString('zh-CN')}`
    : '优先显示本地缓存，后台静默刷新 skill-home 目录'
})

const detailCompatibility = computed(() =>
  detailRow.value?.slug ? compatibilityBySlug.value.get(detailRow.value.slug) || null : null,
)

function syncDetailSelection() {
  if (!detailRow.value) return
  const nextRow =
    installedBySlug.value.get(detailRow.value.slug)
    || storeRows.value.find((item) => item.slug === detailRow.value?.slug)
    || null
  if (nextRow) {
    detailRow.value = nextRow
  }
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
    runtimeSnapshot.value = snapshot
    instanceSkillCatalog.value = catalog
    syncDetailSelection()
  } finally {
    if (!options.silent) {
      targetLoading.value = false
    }
  }
}

async function loadStoreCatalog() {
  const serverOrigin = selectedServerOrigin.value
  if (!serverOrigin) {
    storeCatalog.value = []
    storeCheckedAt.value = null
    return
  }
  const cached = await desktopApi.cache.getSkillHomeCatalog(serverOrigin).catch(() => null)
  if (cached) {
    storeCatalog.value = cached.skills
    storeCheckedAt.value = cached.checkedAt
  } else {
    storeLoading.value = true
  }
  storeRefreshing.value = true
  try {
    const response = await desktopApi.cloud.listSkillHomeCatalog(serverOrigin)
    storeCatalog.value = response.skills
    storeCheckedAt.value = response.checkedAt
  } catch (error) {
    if (!cached?.skills?.length) {
      message.error(resolveDesktopFeedbackMessage(error, 'Skill 商店加载失败，请稍后重试。'))
    }
  } finally {
    storeRefreshing.value = false
    storeLoading.value = false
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
      runtimeSnapshot.value = null
      instanceSkillCatalog.value = []
      storeCatalog.value = []
      selectedInstanceId.value = ''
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

    await Promise.all([
      nextTargetId
        ? loadTargetSkills(nextTargetId)
        : Promise.resolve().then(() => {
            runtimeSnapshot.value = null
            instanceSkillCatalog.value = []
          }),
      loadStoreCatalog(),
    ])
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, skillsFeedback.loadFailed))
  } finally {
    ready.value = true
    loading.value = false
  }
}

async function refreshSkills() {
  await Promise.all([
    selectedInstanceId.value ? loadTargetSkills(selectedInstanceId.value) : Promise.resolve(),
    loadStoreCatalog(),
  ])
}

function handleSkillsPageChange(page: number) {
  const nextPage = Math.min(skillsPageCount.value, Math.max(1, Number(page) || 1))
  skillsPage.value = nextPage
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

async function loadDetailForItem(item: SkillsListRowItem) {
  const activeInstanceId = normalizeInstanceId(selectedInstanceId.value)
  const activeSlug = item.slug
  const requestToken = ++detailRequestToken
  detailLoading.value = true
  detailData.value = null
  envItems.value = []
  try {
    const detailPromise =
      item.namespace && item.name
        ? desktopApi.cloud
            .getSkillHomeSkillDetail(selectedServerOrigin.value, item.namespace, item.name)
            .catch(() => null)
        : Promise.resolve(null)
    const detail = await detailPromise
    const envKeys = collectSkillCredentialEnvKeys(item, detail)
    const env =
      activeInstanceId && envKeys.length
        ? await desktopApi.cloud
            .getOpenClawSecretEnv(activeInstanceId, envKeys)
            .catch(() => ({ items: [] }))
        : { items: [] }
    if (
      requestToken !== detailRequestToken
      || normalizeInstanceId(selectedInstanceId.value) !== activeInstanceId
      || detailRow.value?.slug !== activeSlug
    ) {
      return
    }
    detailData.value = detail
    envItems.value = env.items
  } finally {
    if (requestToken === detailRequestToken) {
      detailLoading.value = false
    }
  }
}

function openDetail(item: SkillsListRowItem) {
  detailRow.value = item
  detailVisible.value = true
  resetEnvDrafts()
  void loadDetailForItem(item)
}

function closeDetail() {
  detailRequestToken += 1
  detailVisible.value = false
  detailRow.value = null
  detailData.value = null
  envItems.value = []
  resetEnvDrafts()
}

async function installStoreSkill(item: SkillsListRowItem) {
  if (!selectedInstanceId.value) {
    message.warning('请先选择一个远程实例。')
    return
  }
  if (!item.downloadUrl) {
    message.warning('当前技能缺少可下载版本，暂时无法安装。')
    return
  }
  installingSlug.value = item.slug
  try {
    await desktopApi.cloud.installSkillHomeSkill(selectedInstanceId.value, {
      namespace: item.namespace,
      name: item.name,
      version: item.latestVersion,
      downloadUrl: item.downloadUrl,
    })
    await loadTargetSkills(selectedInstanceId.value)
    syncDetailSelection()
    if (detailRow.value?.slug === item.slug) {
      await loadDetailForItem(detailRow.value)
    }
    message.success('技能已安装到运行时工作区。')
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, '从 Skill 商店安装失败，请稍后重试。'))
  } finally {
    installingSlug.value = null
  }
}

async function removeRuntimeSkill(item: SkillsListRowItem) {
  if (!selectedInstanceId.value) return
  uninstallingSlug.value = item.slug
  try {
    await desktopApi.cloud.uninstallRuntimeSkill(selectedInstanceId.value, item.slug)
    await loadTargetSkills(selectedInstanceId.value)
    syncDetailSelection()
    if (detailRow.value?.slug === item.slug) {
      await loadDetailForItem(detailRow.value)
    }
    message.success('运行时技能已移除。')
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, '移除运行时技能失败，请稍后重试。'))
  } finally {
    uninstallingSlug.value = null
  }
}

async function saveSecretEnv(payload: { key: string; value: string }) {
  if (!selectedInstanceId.value) return
  envSavingKey.value = payload.key
  try {
    const response = await desktopApi.cloud.updateOpenClawSecretEnv(selectedInstanceId.value, {
      values: {
        [payload.key]: payload.value,
      },
      clearKeys: [],
    })
    envItems.value = response.items
    clearEnvDraft(payload.key)
    showSecretEnvSaveFeedback(response, '保存')
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, '环境变量保存失败，请稍后重试。'))
  } finally {
    envSavingKey.value = null
  }
}

async function clearSecretEnv(key: string) {
  if (!selectedInstanceId.value) return
  envSavingKey.value = key
  try {
    const response = await desktopApi.cloud.updateOpenClawSecretEnv(selectedInstanceId.value, {
      values: {},
      clearKeys: [key],
    })
    envItems.value = response.items
    clearEnvDraft(key)
    showSecretEnvSaveFeedback(response, '清空')
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, '环境变量清空失败，请稍后重试。'))
  } finally {
    envSavingKey.value = null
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
    if (detailRow.value) {
      syncDetailSelection()
      if (detailRow.value) {
        resetEnvDrafts()
        await loadDetailForItem(detailRow.value)
      }
    }
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, skillsFeedback.loadInstanceFailed))
  }
})

watch([activeView, selectedCategory, searchQuery, selectedInstanceId], () => {
  skillsPage.value = 1
})

watch(
  () => filteredRows.value.length,
  (count) => {
    if (count === 0) {
      skillsPage.value = 1
      return
    }
    if (skillsPage.value > skillsPageCount.value) {
      skillsPage.value = skillsPageCount.value
    }
  },
)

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
      description: '刷新技能中心的实例快照和商店缓存',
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
    handleSkillsSearchRequest(
      new CustomEvent<DesktopSkillsSearchRequestDetail>(DESKTOP_SKILLS_SEARCH_REQUEST, {
        detail: { query: pendingQuery },
      }),
    )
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
    <section class="desktop-panel skills-shell">
      <template v-if="!isLoggedIn">
        <div class="skills-login-state">
          <NEmpty
            :description="skillsFeedback.loginDescription"
          >
            <template #extra>
              <NButton type="primary" strong @click="router.push('/desktop/login')">
                {{ skillsFeedback.loginAction }}
              </NButton>
            </template>
          </NEmpty>
        </div>
      </template>

      <template v-else>
        <header class="skills-toolbar">
          <div class="skills-toolbar-block skills-toolbar-heading">
            <div class="skills-toolbar-title">技能中心</div>
            <div class="skills-toolbar-copy">{{ currentWorkspaceName }}</div>
          </div>

          <div class="skills-toolbar-tabs">
            <button
              v-for="view in viewOptions"
              :key="view.key"
              type="button"
              class="skills-view-tab"
              :class="{ 'skills-view-tab-active': activeView === view.key }"
              @click="activeView = view.key"
            >
              <span>{{ view.label }}</span>
            </button>
          </div>

          <div class="skills-toolbar-block skills-toolbar-search">
            <NInput
              ref="searchInputRef"
              v-model:value="searchQuery"
              size="small"
              clearable
              placeholder="搜索技能名、slug、描述、标签"
            />
          </div>

          <div class="skills-toolbar-block skills-toolbar-filters">
            <NSelect
              v-if="!workspaceMode"
              v-model:value="selectedInstanceId"
              size="small"
              :options="workspaceOptions"
              :disabled="!workspaceOptions.length"
              placeholder="选择远程实例"
            />
            <NSelect
              v-model:value="selectedCategory"
              size="small"
              :options="categoryOptions"
              placeholder="全部分类"
            />
            <NButton size="small" tertiary circle aria-label="刷新技能列表" @click="refreshSkills">
              <template #icon>
                <DesktopIcon name="refresh" :size="14" />
              </template>
            </NButton>
          </div>
        </header>

        <div class="skills-summary-bar">
          <span>{{ listTitle }}</span>
          <span>{{ listDescription }}</span>
          <span v-if="storeRefreshing && activeView === 'store'">后台刷新中</span>
        </div>

        <div class="skills-list-shell">
          <NSpin :show="loading || targetLoading || (activeView === 'store' && storeLoading)">
            <div v-if="visibleRows.length" class="skills-list">
              <DesktopSkillsCenterRow
                v-for="item in visibleRows"
                :key="item.key"
                :item="item"
                :view="activeView"
                :installing="installingSlug === item.slug"
                :uninstalling="uninstallingSlug === item.slug"
                @details="openDetail(item)"
                @install="void installStoreSkill(item)"
                @uninstall="void removeRuntimeSkill(item)"
              />
            </div>
            <div v-else class="skills-empty-state">
              <NEmpty :description="activeView === 'store' ? '暂无可展示的商店技能。' : '当前实例还没有可展示的运行时技能。'" />
            </div>
          </NSpin>
        </div>

        <div v-if="filteredRows.length > SKILLS_PAGE_SIZE" class="skills-pagination">
          <div class="skills-pagination-copy">{{ skillsResultsCopy }}</div>
          <NPagination
            :page="skillsPage"
            :page-size="SKILLS_PAGE_SIZE"
            :item-count="filteredRows.length"
            :page-slot="7"
            @update:page="handleSkillsPageChange"
          />
        </div>

        <DesktopSkillDetailDrawer
          :visible="detailVisible"
          :item="detailRow"
          :detail="detailData"
          :loading="detailLoading"
          :installing="installingSlug === detailRow?.slug"
          :uninstalling="uninstallingSlug === detailRow?.slug"
          :credential-fields="detailCredentialFields"
          :env-items="envItems"
          :env-drafts="envDrafts"
          :env-saving-key="envSavingKey"
          @close="closeDetail"
          @install="detailRow && installStoreSkill(detailRow)"
          @uninstall="detailRow && removeRuntimeSkill(detailRow)"
          @save-env="saveSecretEnv"
          @clear-env="clearSecretEnv"
          @update-env-draft="updateEnvDraft"
        />
      </template>
    </section>
  </div>
</template>

<style scoped>
.skills-shell {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
  overflow: hidden;
}

.skills-login-state {
  display: flex;
  min-height: 0;
  flex: 1;
  align-items: center;
  justify-content: center;
  padding: 20px;
}

.skills-toolbar {
  display: grid;
  align-items: center;
  gap: 8px;
  grid-template-columns: minmax(140px, auto) auto minmax(220px, 1fr) minmax(260px, auto);
  padding: 10px 12px;
  border-bottom: 1px solid var(--desktop-border);
}

.skills-toolbar-block {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
}

.skills-toolbar-heading {
  flex-direction: column;
  align-items: flex-start;
  gap: 2px;
}

.skills-toolbar-title {
  color: var(--desktop-text);
  font-size: 13px;
  font-weight: 700;
  line-height: 1.4;
}

.skills-toolbar-copy {
  color: var(--desktop-soft);
  font-size: 11px;
  line-height: 1.4;
}

.skills-toolbar-tabs {
  display: inline-flex;
  gap: 4px;
}

.skills-view-tab {
  padding: 5px 9px;
  border: none;
  background: transparent;
  color: var(--desktop-muted);
  font-size: 12px;
  font-weight: 600;
  line-height: 1.4;
  cursor: pointer;
}

.skills-view-tab-active {
  color: var(--desktop-brand-strong);
  background: color-mix(in srgb, var(--desktop-brand-soft) 68%, transparent);
}

.skills-toolbar-search {
  min-width: 0;
}

.skills-toolbar-filters {
  justify-content: flex-end;
}

.skills-summary-bar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding: 7px 12px;
  color: var(--desktop-soft);
  font-size: 11px;
  line-height: 1.5;
  border-bottom: 1px solid var(--desktop-border);
}

.skills-list-shell {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
  overflow: hidden;
}

:deep(.skills-list-shell > .n-spin-container) {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
}

:deep(.skills-list-shell > .n-spin-container > .n-spin-content) {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
}

.skills-list {
  min-height: 0;
  flex: 1;
  overflow-y: auto;
}

.skills-empty-state {
  display: flex;
  min-height: 0;
  flex: 1;
  align-items: center;
  justify-content: center;
  padding: 20px;
}

.skills-pagination {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 8px 12px 10px;
  border-top: 1px solid var(--desktop-border);
}

.skills-pagination-copy {
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.45;
}

@media (max-width: 1180px) {
  .skills-toolbar {
    grid-template-columns: minmax(0, 1fr);
  }

  .skills-toolbar-filters {
    justify-content: flex-start;
    flex-wrap: wrap;
  }

  .skills-pagination {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
