<script setup lang="ts">
import { computed, h, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  NAlert,
  NButton,
  NDataTable,
  NDescriptions,
  NDescriptionsItem,
  NEmpty,
  NForm,
  NFormItem,
  NInput,
  NModal,
  NProgress,
  NSelect,
  NSpin,
  NTag,
  NTimeline,
  NTimelineItem,
  useDialog,
  useMessage,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import {
  createDepartment,
  createOrg,
  deleteDepartment,
  deleteOrg,
  getOrgDingtalkSyncJob,
  getOrgDingtalkConfig,
  getOrgOpenClawWebSearchConfig,
  listDepartments,
  listOrgDingtalkSyncJobs,
  listOrgs,
  syncOrgDingtalk,
  updateOrgDingtalkConfig,
  updateOrgOpenClawWebSearchConfig,
  verifyOrgDingtalkConfig,
} from '../../api/orgs'
import { useAuthStore } from '../../stores/auth'
import type {
  DepartmentResponse,
  DingtalkSyncJobResponse,
  OrgDingtalkConfigUpsert,
  OrgListResponse,
  OrgOpenClawWebSearchConfigUpsert,
} from '../../types'
import { formatDate } from '../../utils/format'
import {
  createDefaultWebSearchForm,
  normalizeWebSearchProvider,
} from './webSearchProviderDefaults'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

interface DepartmentTreeRow extends DepartmentResponse {
  children?: DepartmentTreeRow[]
}

const message = useMessage()
const dialog = useDialog()
const auth = useAuthStore()

const orgs = ref<OrgListResponse[]>([])
const departments = ref<DepartmentResponse[]>([])
const loading = ref(true)
const deptLoading = ref(false)
const orgSearch = ref('')
const deptSearch = ref('')
const showOrgModal = ref(false)
const showDeptModal = ref(false)
const newOrgName = ref('')
const newDeptName = ref('')
const selectedOrgId = ref<string | null>(null)
const createLoading = ref(false)
const webSearchLoading = ref(false)
const webSearchSaving = ref(false)
const webSearchSecretInput = ref('')
const webSearchForm = ref<OrgOpenClawWebSearchConfigUpsert>(createDefaultWebSearchForm())
const webSearchHasApiKey = ref(false)
const webSearchApiKeyMasked = ref('')
const dingtalkLoading = ref(false)
const dingtalkSaving = ref(false)
const dingtalkVerifying = ref(false)
const dingtalkSyncing = ref(false)
const dingtalkJobs = ref<DingtalkSyncJobResponse[]>([])
const activeSyncJob = ref<DingtalkSyncJobResponse | null>(null)
const syncDetailJob = ref<DingtalkSyncJobResponse | null>(null)
const syncDetailLoading = ref(false)
const showSyncDetailModal = ref(false)
const dingtalkSecretInput = ref('')
const dingtalkLastVerifiedAt = ref<string | null>(null)
const dingtalkLastVerifyResult = ref<Record<string, unknown>>({})
const dingtalkForm = ref<OrgDingtalkConfigUpsert>({
  enabled: true,
  app_key: '',
  app_secret: null,
  redirect_uri: '',
  login_policy: 'synced_only',
  corp_id: null,
})
const dingtalkHasSecret = ref(false)
const dingtalkSecretMasked = ref('')

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '设置', path: '/settings/users' },
  { label: '组织与部门' },
]

const isSuperAdmin = computed(() => auth.user?.type === 'superadmin')

const visibleOrgs = computed(() => {
  if (isSuperAdmin.value) return orgs.value

  const currentOrgId = auth.user?.org_id
  if (!currentOrgId) return []

  return orgs.value.filter((org) => org.id === currentOrgId)
})

const filteredOrgs = computed(() => {
  const keyword = orgSearch.value.trim().toLowerCase()
  if (!keyword) return visibleOrgs.value
  return visibleOrgs.value.filter((org) => org.name.toLowerCase().includes(keyword))
})

const selectedOrg = computed(
  () => visibleOrgs.value.find((org) => org.id === selectedOrgId.value) ?? null,
)

const deptNameMap = computed(() => {
  const map = new Map<string, string>()
  departments.value.forEach((dept) => map.set(dept.id, dept.name))
  return map
})

function buildDepartmentTree(source: DepartmentResponse[]) {
  const byId = new Map<string, DepartmentTreeRow>()
  const roots: DepartmentTreeRow[] = []

  source.forEach((dept) => {
    byId.set(dept.id, { ...dept, children: [] })
  })

  source.forEach((dept) => {
    const current = byId.get(dept.id)
    if (!current) return
    if (dept.parent_id) {
      const parent = byId.get(dept.parent_id)
      if (parent) {
        parent.children = parent.children || []
        parent.children.push(current)
        return
      }
    }
    roots.push(current)
  })

  const sortNodes = (nodes: DepartmentTreeRow[]) => {
    nodes.sort((a, b) => {
      if (a.sort_order !== b.sort_order) return a.sort_order - b.sort_order
      return new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
    })
    nodes.forEach((node) => {
      if (node.children?.length) sortNodes(node.children)
    })
  }

  sortNodes(roots)
  return roots
}

function filterDepartmentTree(nodes: DepartmentTreeRow[], keyword: string): DepartmentTreeRow[] {
  if (!keyword) return nodes
  const lowered = keyword.toLowerCase()
  const walk = (items: DepartmentTreeRow[]): DepartmentTreeRow[] => {
    const result: DepartmentTreeRow[] = []
    items.forEach((item) => {
      const children = item.children?.length ? walk(item.children) : []
      const matched = item.name.toLowerCase().includes(lowered)
      if (matched || children.length > 0) {
        result.push({
          ...item,
          children,
        })
      }
    })
    return result
  }
  return walk(nodes)
}

const departmentTreeData = computed(() => buildDepartmentTree(departments.value))
const filteredDeptTree = computed(() =>
  filterDepartmentTree(departmentTreeData.value, deptSearch.value.trim()),
)

const orgPanelTitle = computed(() => (isSuperAdmin.value ? '组织列表' : '当前组织'))
const orgContextLabel = computed(() => (isSuperAdmin.value ? '当前选中组织' : '当前组织'))
const visibleOrgCountLabel = computed(() => `${visibleOrgs.value.length} 个组织`)
const departmentCountLabel = computed(() => `${departments.value.length} 个部门`)
const webSearchProviderLabel = computed(() =>
  webSearchForm.value.provider === 'metaso' ? 'Metaso' : 'Kimi / Moonshot',
)
const webSearchApiKeyLabel = computed(() =>
  webSearchForm.value.provider === 'metaso' ? 'Metaso API Key' : 'Kimi / Moonshot API Key',
)
const webSearchApiKeyPlaceholder = computed(() => {
  if (webSearchHasApiKey.value) {
    return '留空则保持现有密钥不变'
  }
  return webSearchForm.value.provider === 'metaso'
    ? '请输入组织级 Metaso API Key'
    : '请输入组织级 Kimi / Moonshot API Key'
})
const webSearchStatusMeta = computed(() => {
  if (!selectedOrg.value) {
    return {
      description: '先选择一个组织，再决定是否启用组织级 Web Search 覆盖。',
    }
  }
  if (!webSearchForm.value.enabled) {
    return {
      description: '当前未启用组织级覆盖，OpenClaw 实例会继续继承平台默认的 Web Search 配置。',
    }
  }
  if (!webSearchHasApiKey.value) {
    return {
      description: `已启用组织级覆盖，但当前仍依赖平台默认 ${webSearchProviderLabel.value} API Key。`,
    }
  }
  return {
    description: `当前组织已保存独立的 ${webSearchProviderLabel.value} Web Search API Key，运行时会优先使用该覆盖配置。`,
  }
})
const latestDingtalkJob = computed(() => dingtalkJobs.value[0] ?? null)
const dingtalkPolicyLabel = computed(() =>
  dingtalkForm.value.login_policy === 'auto_create_within_org'
    ? '允许组织内自动建号登录'
    : '仅允许已同步成员登录',
)
const dingtalkStatusMeta = computed(() => {
  if (!selectedOrg.value) {
    return {
      description: '先选择一个组织，再配置钉钉登录与通讯录同步。',
    }
  }
  if (!dingtalkForm.value.app_key.trim() && !dingtalkForm.value.redirect_uri.trim() && !dingtalkHasSecret.value) {
    return {
      description: '当前组织尚未保存钉钉扫码登录配置，请先补全 AppKey、AppSecret 和 Redirect URI。',
    }
  }
  if (!dingtalkHasSecret.value) {
    return {
      description: '已开启组织配置，但还缺少可用的 AppSecret。',
    }
  }
  return {
    description: '扫码登录配置已保存，建议在首次使用前先校验配置并同步通讯录。',
  }
})
const dingtalkLastVerifiedLabel = computed(() =>
  dingtalkLastVerifiedAt.value ? formatDate(dingtalkLastVerifiedAt.value) : '尚未校验',
)
const latestDingtalkJobSummary = computed(() => {
  const job = latestDingtalkJob.value
  if (!job) return '还没有同步记录，首次接入建议先触发一次全量同步。'
  if (job.error_message) return job.error_message
  const summary = job.summary_json || {}
  return [
    `部门新增 ${summary.departments_created ?? 0}`,
    `部门更新 ${summary.departments_updated ?? 0}`,
    `用户新增 ${summary.users_created ?? 0}`,
    `用户更新 ${summary.users_updated ?? 0}`,
  ].join(' / ')
})
const dingtalkPolicyOptions = [
  { label: '仅允许已同步成员登录', value: 'synced_only' },
  { label: '允许组织内自动建号登录', value: 'auto_create_within_org' },
]
const webSearchProviderOptions = [
  { label: 'Metaso', value: 'metaso' },
  { label: 'Kimi / Moonshot', value: 'kimi' },
]
const webSearchModeOptions = [
  { label: '继承平台默认', value: 'inherit' },
  { label: '启用组织覆盖', value: 'override' },
]
let syncJobPollTimer: number | null = null

function normalizeSyncSummary(job: DingtalkSyncJobResponse | null) {
  const summary = (job?.summary_json || {}) as Record<string, unknown>
  return {
    stage: String(summary.stage || ''),
    stageLabel: String(summary.stage_label || '-'),
    progressPercent: Number(summary.progress_percent ?? (job?.status === 'success' || job?.status === 'partial_success' ? 100 : 0)),
    timeline: Array.isArray(summary.timeline) ? summary.timeline as Array<Record<string, unknown>> : [],
    errors: Array.isArray(summary.errors) ? summary.errors as Array<Record<string, unknown>> : [],
    departmentSamples: typeof summary.department_samples === 'object' && summary.department_samples
      ? summary.department_samples as Record<string, Array<Record<string, unknown>>>
      : { created: [], updated: [], removed: [] },
    userSamples: typeof summary.user_samples === 'object' && summary.user_samples
      ? summary.user_samples as Record<string, Array<Record<string, unknown>>>
      : { created: [], updated: [], removed: [] },
    departmentsCreated: Number(summary.departments_created ?? 0),
    departmentsUpdated: Number(summary.departments_updated ?? 0),
    departmentsMarkedRemoved: Number(summary.departments_marked_removed ?? 0),
    usersCreated: Number(summary.users_created ?? 0),
    usersUpdated: Number(summary.users_updated ?? 0),
    usersMarkedRemoved: Number(summary.users_marked_removed ?? 0),
    departmentsSeen: Number(summary.departments_seen ?? 0),
    usersSeen: Number(summary.users_seen ?? 0),
  }
}

function syncJobStatusType(statusValue: string) {
  if (statusValue === 'success') return 'success'
  if (statusValue === 'partial_success') return 'warning'
  if (statusValue === 'failed') return 'error'
  return 'info'
}

function describeSyncJob(job: DingtalkSyncJobResponse | null) {
  const summary = normalizeSyncSummary(job)
  return [
    `部门发现 ${summary.departmentsSeen}`,
    `部门新增 ${summary.departmentsCreated}`,
    `部门更新 ${summary.departmentsUpdated}`,
    `成员发现 ${summary.usersSeen}`,
    `成员新增 ${summary.usersCreated}`,
    `成员更新 ${summary.usersUpdated}`,
  ].join(' / ')
}

function formatSyncSampleLabel(item: Record<string, unknown>) {
  const name = String(item.name || item.remote_id || '-')
  const remoteId = item.remote_id ? ` (${String(item.remote_id)})` : ''
  return `${name}${remoteId}`
}

function resetDingtalkForm() {
  dingtalkForm.value = {
    enabled: true,
    app_key: '',
    app_secret: null,
    redirect_uri: '',
    login_policy: 'synced_only',
    corp_id: null,
  }
  dingtalkHasSecret.value = false
  dingtalkSecretMasked.value = ''
  dingtalkSecretInput.value = ''
  dingtalkLastVerifiedAt.value = null
  dingtalkLastVerifyResult.value = {}
}

function resetWebSearchForm() {
  webSearchForm.value = createDefaultWebSearchForm()
  webSearchHasApiKey.value = false
  webSearchApiKeyMasked.value = ''
  webSearchSecretInput.value = ''
}

function applyDingtalkConfig(config: {
  enabled: boolean
  app_key: string
  redirect_uri: string
  login_policy: 'synced_only' | 'auto_create_within_org'
  corp_id: string | null
  has_secret: boolean
  app_secret_masked: string
  last_verified_at?: string | null
  last_verified_result_json?: Record<string, unknown>
}) {
  dingtalkForm.value = {
    enabled: config.enabled,
    app_key: config.app_key,
    app_secret: null,
    redirect_uri: config.redirect_uri,
    login_policy: config.login_policy,
    corp_id: config.corp_id,
  }
  dingtalkHasSecret.value = config.has_secret
  dingtalkSecretMasked.value = config.app_secret_masked
  dingtalkSecretInput.value = ''
  dingtalkLastVerifiedAt.value = config.last_verified_at ?? null
  dingtalkLastVerifyResult.value = config.last_verified_result_json ?? {}
}

function applyWebSearchConfig(config: {
  enabled: boolean
  provider: string
  has_api_key: boolean
  api_key_masked: string
}) {
  webSearchForm.value = {
    enabled: config.enabled,
    provider: normalizeWebSearchProvider(config.provider),
    api_key: null,
  }
  webSearchHasApiKey.value = config.has_api_key
  webSearchApiKeyMasked.value = config.api_key_masked
  webSearchSecretInput.value = ''
}

function resolveNextSelectedOrg(preferredId?: string | null) {
  if (preferredId && visibleOrgs.value.some((org) => org.id === preferredId)) {
    return preferredId
  }

  const currentOrgId = auth.user?.org_id
  if (currentOrgId && visibleOrgs.value.some((org) => org.id === currentOrgId)) {
    return currentOrgId
  }

  return visibleOrgs.value[0]?.id ?? null
}

async function loadDepts(orgId: string) {
  deptLoading.value = true
  try {
    departments.value = await listDepartments(orgId, { includeAll: true })
  } finally {
    deptLoading.value = false
  }
}

async function loadDingtalk(orgId: string) {
  dingtalkLoading.value = true
  try {
    const [jobs] = await Promise.all([
      listOrgDingtalkSyncJobs(orgId),
      (async () => {
        try {
          const config = await getOrgDingtalkConfig(orgId)
          applyDingtalkConfig(config)
        } catch (e: unknown) {
          const err = e as { response?: { status?: number } }
          if (err.response?.status === 404) {
            resetDingtalkForm()
            return
          }
          throw e
        }
      })(),
    ])
    dingtalkJobs.value = jobs
    const runningJob = jobs.find((item) => item.status === 'pending' || item.status === 'running') ?? null
    activeSyncJob.value = runningJob
    if (runningJob) {
      syncDetailJob.value = runningJob
      stopSyncJobPolling()
      syncJobPollTimer = window.setTimeout(() => {
        void refreshSyncJob(runningJob.id, { silent: true, notifyOnFinish: true })
      }, 1500)
    }
  } catch {
    message.error('加载钉钉配置失败')
  } finally {
    dingtalkLoading.value = false
  }
}

async function loadWebSearch(orgId: string) {
  webSearchLoading.value = true
  try {
    try {
      const config = await getOrgOpenClawWebSearchConfig(orgId)
      applyWebSearchConfig(config)
    } catch (e: unknown) {
      const err = e as { response?: { status?: number } }
      if (err.response?.status === 404) {
        resetWebSearchForm()
        return
      }
      throw e
    }
  } catch {
    message.error('加载 Web Search 覆盖配置失败')
  } finally {
    webSearchLoading.value = false
  }
}

function stopSyncJobPolling() {
  if (syncJobPollTimer !== null) {
    window.clearTimeout(syncJobPollTimer)
    syncJobPollTimer = null
  }
}

async function refreshSyncJob(
  jobId: string,
  { silent = false, notifyOnFinish = false }: { silent?: boolean; notifyOnFinish?: boolean } = {},
) {
  if (!selectedOrgId.value) return
  if (!silent) syncDetailLoading.value = true
  try {
    const job = await getOrgDingtalkSyncJob(selectedOrgId.value, jobId)
    activeSyncJob.value = job.status === 'pending' || job.status === 'running' ? job : null
    syncDetailJob.value = job
    dingtalkJobs.value = [job, ...dingtalkJobs.value.filter((item) => item.id !== job.id)]

    if (job.status === 'pending' || job.status === 'running') {
      stopSyncJobPolling()
      syncJobPollTimer = window.setTimeout(() => {
        void refreshSyncJob(jobId, { silent: true, notifyOnFinish: true })
      }, 1500)
    } else {
      stopSyncJobPolling()
      await Promise.all([loadDingtalk(selectedOrgId.value), loadDepts(selectedOrgId.value)])
      if (notifyOnFinish) {
        if (job.status === 'failed') {
          message.error(job.error_message || '同步失败，请查看详情')
        } else if (job.status === 'partial_success') {
          message.warning('同步完成，但存在部分异常，请查看详情')
        } else {
          message.success('同步完成')
        }
      }
    }
  } catch (e: unknown) {
    stopSyncJobPolling()
    const err = e as { response?: { data?: { detail?: string } } }
    if (!silent) message.error(err.response?.data?.detail ?? '读取同步任务状态失败')
  } finally {
    if (!silent) syncDetailLoading.value = false
  }
}

async function openSyncDetail(job: DingtalkSyncJobResponse) {
  syncDetailJob.value = job
  showSyncDetailModal.value = true
  await refreshSyncJob(job.id, { notifyOnFinish: false })
}

async function selectOrg(orgId: string) {
  if (!visibleOrgs.value.some((org) => org.id === orgId)) return
  stopSyncJobPolling()
  activeSyncJob.value = null
  selectedOrgId.value = orgId
  deptSearch.value = ''
  await Promise.all([loadDepts(orgId), loadDingtalk(orgId), loadWebSearch(orgId)])
}

async function loadOrgs(preferredId?: string | null) {
  stopSyncJobPolling()
  orgs.value = await listOrgs()

  const nextOrgId = resolveNextSelectedOrg(preferredId)
  selectedOrgId.value = nextOrgId

  if (!nextOrgId) {
    departments.value = []
    dingtalkJobs.value = []
    activeSyncJob.value = null
    syncDetailJob.value = null
    resetDingtalkForm()
    resetWebSearchForm()
    return
  }

  await Promise.all([loadDepts(nextOrgId), loadDingtalk(nextOrgId), loadWebSearch(nextOrgId)])
}

const deptColumns: DataTableColumns<DepartmentTreeRow> = [
  {
    title: '部门名称',
    key: 'name',
    ellipsis: { tooltip: true },
    sorter: (a, b) => a.name.localeCompare(b.name),
  },
  {
    title: '上级部门',
    key: 'parent_id',
    width: 150,
    render: (row) => {
      if (!row.parent_id) return '根部门'
      return deptNameMap.value.get(row.parent_id) ?? row.parent_id
    },
  },
  {
    title: '排序',
    key: 'sort_order',
    width: 90,
    sorter: (a, b) => a.sort_order - b.sort_order,
  },
  {
    title: '创建时间',
    key: 'created_at',
    width: 180,
    render: (row) => formatDate(row.created_at),
    sorter: (a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime(),
  },
  {
    title: '操作',
    key: 'actions',
    width: 100,
    render: (row) =>
      h(
        NButton,
        {
          size: 'small',
          type: 'error',
          onClick: () => handleDeleteDept(row.id, row.name),
        },
        () => '删除',
      ),
  },
]

const dingtalkJobColumns: DataTableColumns<DingtalkSyncJobResponse> = [
  {
    title: '状态',
    key: 'status',
    width: 120,
    render: (row) => {
      const type = syncJobStatusType(row.status)
      return h(NTag, { size: 'small', type, bordered: false }, () => row.status)
    },
  },
  {
    title: '阶段',
    key: 'stage',
    width: 140,
    render: (row) => normalizeSyncSummary(row).stageLabel,
  },
  {
    title: '开始时间',
    key: 'started_at',
    width: 180,
    render: (row) => (row.started_at ? formatDate(row.started_at) : '-'),
  },
  {
    title: '结果摘要',
    key: 'summary_json',
    ellipsis: { tooltip: true },
    render: (row) => {
      if (row.error_message) return row.error_message
      return describeSyncJob(row)
    },
  },
  {
    title: '操作',
    key: 'actions',
    width: 96,
    render: (row) =>
      h(
        NButton,
        {
          size: 'small',
          secondary: true,
          onClick: () => {
            void openSyncDetail(row)
          },
        },
        () => '详情',
      ),
  },
]

function handleDeleteOrg(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除组织「${name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteOrg(id)
        message.success('已删除')
        await loadOrgs(selectedOrgId.value === id ? null : selectedOrgId.value)
      } catch {
        message.error('删除失败')
      }
    },
  })
}

function handleDeleteDept(id: string, name: string) {
  dialog.warning({
    title: '确认删除',
    content: `确定要删除部门「${name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteDepartment(id)
        message.success('已删除')
        if (selectedOrgId.value) await loadDepts(selectedOrgId.value)
      } catch {
        message.error('删除失败')
      }
    },
  })
}

async function handleCreateOrg() {
  if (!newOrgName.value.trim()) {
    message.warning('请输入组织名称')
    return
  }
  createLoading.value = true
  try {
    const created = await createOrg({ name: newOrgName.value.trim() })
    message.success('创建成功')
    showOrgModal.value = false
    newOrgName.value = ''
    await loadOrgs(created.id)
  } catch {
    message.error('创建失败')
  } finally {
    createLoading.value = false
  }
}

async function handleCreateDept() {
  if (!newDeptName.value.trim() || !selectedOrgId.value) {
    message.warning('请选择组织并输入部门名称')
    return
  }
  createLoading.value = true
  try {
    await createDepartment(selectedOrgId.value, { name: newDeptName.value.trim() })
    message.success('创建成功')
    showDeptModal.value = false
    newDeptName.value = ''
    await loadDepts(selectedOrgId.value)
  } catch {
    message.error('创建失败')
  } finally {
    createLoading.value = false
  }
}

async function handleSaveDingtalk() {
  if (!selectedOrgId.value) return
  dingtalkSaving.value = true
  try {
    const payload: OrgDingtalkConfigUpsert = {
      ...dingtalkForm.value,
      enabled: true,
      app_secret: dingtalkSecretInput.value.trim() ? dingtalkSecretInput.value.trim() : null,
      corp_id: dingtalkForm.value.corp_id?.trim() || null,
      redirect_uri: dingtalkForm.value.redirect_uri.trim(),
      app_key: dingtalkForm.value.app_key.trim(),
    }
    const config = await updateOrgDingtalkConfig(selectedOrgId.value, payload)
    applyDingtalkConfig(config)
    message.success('钉钉配置已保存')
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '保存钉钉配置失败')
  } finally {
    dingtalkSaving.value = false
  }
}

async function handleSaveWebSearch() {
  if (!selectedOrgId.value) return
  webSearchSaving.value = true
  try {
    const payload: OrgOpenClawWebSearchConfigUpsert = {
      enabled: webSearchForm.value.enabled,
      provider: normalizeWebSearchProvider(webSearchForm.value.provider),
      api_key: webSearchSecretInput.value.trim() ? webSearchSecretInput.value.trim() : null,
    }
    const config = await updateOrgOpenClawWebSearchConfig(selectedOrgId.value, payload)
    applyWebSearchConfig(config)
    message.success('Web Search 覆盖配置已保存')
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '保存 Web Search 覆盖配置失败')
  } finally {
    webSearchSaving.value = false
  }
}

async function handleVerifyDingtalk() {
  if (!selectedOrgId.value) return
  dingtalkVerifying.value = true
  try {
    const result = await verifyOrgDingtalkConfig(selectedOrgId.value)
    message.success(result.detail || '校验通过')
    await loadDingtalk(selectedOrgId.value)
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '校验失败')
  } finally {
    dingtalkVerifying.value = false
  }
}

async function handleSyncDingtalk() {
  if (!selectedOrgId.value) return
  dialog.info({
    title: '确认同步通讯录',
    content: `将开始同步组织「${selectedOrg.value?.name || ''}」的钉钉部门和成员信息。同步期间会更新任务进度，可能产生新增、更新和失效标记。是否继续？`,
    positiveText: '开始同步',
    negativeText: '取消',
    onPositiveClick: async () => {
      dingtalkSyncing.value = true
      try {
        const result = await syncOrgDingtalk(selectedOrgId.value as string)
        activeSyncJob.value = result
        syncDetailJob.value = result
        showSyncDetailModal.value = true
        dingtalkJobs.value = [result, ...dingtalkJobs.value.filter((item) => item.id !== result.id)]
        await refreshSyncJob(result.id, { silent: true, notifyOnFinish: true })
      } catch (e: unknown) {
        const err = e as { response?: { data?: { detail?: string } } }
        message.error(err.response?.data?.detail ?? '同步失败')
      } finally {
        dingtalkSyncing.value = false
      }
    },
  })
}

function onOrgModalShow(show: boolean) {
  showOrgModal.value = show
  if (!show) newOrgName.value = ''
}

function onDeptModalShow(show: boolean) {
  showDeptModal.value = show
  if (!show) newDeptName.value = ''
}

function onSyncDetailModalShow(show: boolean) {
  showSyncDetailModal.value = show
  if (!show && !activeSyncJob.value) {
    syncDetailJob.value = null
  }
}

onMounted(async () => {
  loading.value = true
  try {
    await loadOrgs()
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  stopSyncJobPolling()
})
</script>

<template>
  <div class="space-y-6">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NSpin :show="loading">
      <div class="grid gap-6 xl:grid-cols-[320px_minmax(0,1fr)]">
        <NCard :title="orgPanelTitle">
          <template #header-extra>
            <NTag size="small" :bordered="false">{{ visibleOrgCountLabel }}</NTag>
          </template>

          <div class="space-y-4">
            <div v-if="isSuperAdmin" class="flex flex-wrap items-center gap-3">
              <NInput
                v-model:value="orgSearch"
                placeholder="搜索组织名称"
                clearable
                style="max-width: 220px"
              />
              <NButton type="primary" @click="showOrgModal = true">新增组织</NButton>
            </div>

            <div
              v-else
              class="rounded-lg border border-blue-100 bg-blue-50 px-3 py-2 text-sm text-blue-700"
            >
              当前账号只展示所属组织，部门管理会始终作用于这个组织。
            </div>

            <NEmpty
              v-if="filteredOrgs.length === 0"
              :description="isSuperAdmin ? '暂无组织' : '当前账号未关联组织'"
            />

            <div v-else class="space-y-3">
              <div
                v-for="org in filteredOrgs"
                :key="org.id"
                class="cursor-pointer rounded-xl border p-4 transition"
                :class="
                  selectedOrgId === org.id
                    ? 'border-blue-500 bg-blue-50 shadow-sm'
                    : 'border-gray-200 bg-white hover:border-gray-300'
                "
                @click="selectOrg(org.id)"
              >
                <div class="flex items-start justify-between gap-3">
                  <div class="min-w-0">
                    <div class="truncate font-medium text-gray-900">{{ org.name }}</div>
                    <div class="mt-1 text-xs text-gray-500">创建于 {{ formatDate(org.created_at) }}</div>
                  </div>

                  <div class="flex items-center gap-2">
                    <NTag size="small" :bordered="false">{{ org.plan || 'free' }}</NTag>
                    <NButton
                      v-if="isSuperAdmin"
                      text
                      type="error"
                      size="tiny"
                      @click.stop="handleDeleteOrg(org.id, org.name)"
                    >
                      删除
                    </NButton>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </NCard>

        <div class="space-y-4">
          <NCard v-if="selectedOrg" class="overflow-hidden">
            <div class="flex flex-wrap items-start justify-between gap-4 rounded-2xl border border-slate-200 bg-[linear-gradient(135deg,#f8fafc_0%,#eef6ff_52%,#f8fafc_100%)] p-5">
              <div class="min-w-0">
                <div class="text-xs font-medium uppercase tracking-[0.12em] text-gray-400">
                  {{ orgContextLabel }}
                </div>
                <div class="mt-2 text-2xl font-semibold text-gray-900">
                  {{ selectedOrg.name }}
                </div>
                <p class="mt-2 text-sm text-gray-500">
                  当前部门列表展示的是组织「{{ selectedOrg.name }}」下的全部部门，新增和删除操作也会作用于该组织。
                </p>
              </div>

              <div class="flex flex-wrap gap-2">
                <NTag size="small" :bordered="false">{{ selectedOrg.plan || 'free' }}</NTag>
                <NTag size="small" type="info" :bordered="false">{{ departmentCountLabel }}</NTag>
                <NTag size="small" type="default" :bordered="false">
                  创建于 {{ formatDate(selectedOrg.created_at) }}
                </NTag>
              </div>
            </div>
          </NCard>

          <NCard class="overflow-hidden">
            <template #header>
              <div class="flex items-center justify-between gap-3">
                <div>
                  <div class="font-medium text-gray-900">OpenClaw Web Search</div>
                  <div v-if="selectedOrg" class="text-sm text-gray-500">
                    为组织「{{ selectedOrg.name }}」提供实例启用 Web Search 时使用的 Provider 与凭证
                  </div>
                </div>
                <NTag size="small" :type="webSearchForm.enabled ? 'success' : 'default'" :bordered="false">
                  {{ webSearchForm.enabled ? '组织覆盖已启用' : '继承平台默认' }}
                </NTag>
              </div>
            </template>

            <NEmpty v-if="!selectedOrg" description="请先选择组织" />
            <NSpin v-else :show="webSearchLoading">
              <div class="grid gap-6 xl:grid-cols-[minmax(0,360px)_minmax(0,1fr)]">
                <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <div class="mb-4">
                    <div class="text-sm font-medium text-slate-900">组织级覆盖</div>
                    <div class="mt-1 text-sm text-slate-500">
                      这里不直接启用实例能力，只决定实例打开 Web Search 开关后使用哪个 Provider 以及哪套凭证。
                    </div>
                  </div>
                  <NForm label-placement="top">
                    <NFormItem label="是否启用组织覆盖">
                      <NSelect
                        :value="webSearchForm.enabled ? 'override' : 'inherit'"
                        :options="webSearchModeOptions"
                        @update:value="(value) => { webSearchForm.enabled = value === 'override' }"
                      />
                    </NFormItem>
                    <NFormItem label="Provider">
                      <NSelect
                        v-model:value="webSearchForm.provider"
                        :options="webSearchProviderOptions"
                      />
                    </NFormItem>
                    <NFormItem :label="webSearchApiKeyLabel">
                      <NInput
                        v-model:value="webSearchSecretInput"
                        type="password"
                        show-password-on="click"
                        :placeholder="webSearchApiKeyPlaceholder"
                      />
                      <div v-if="webSearchHasApiKey" class="mt-2 text-xs text-gray-500">
                        当前已保存密钥：{{ webSearchApiKeyMasked }}
                      </div>
                    </NFormItem>
                    <NFormItem>
                      <NButton type="primary" :loading="webSearchSaving" @click="handleSaveWebSearch">
                        保存覆盖配置
                      </NButton>
                    </NFormItem>
                  </NForm>
                </div>

                <div class="space-y-4">
                  <div class="grid gap-3 md:grid-cols-2">
                    <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                      <div class="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">当前状态</div>
                      <p class="mt-3 text-sm leading-6 text-slate-600">{{ webSearchStatusMeta.description }}</p>
                    </div>
                    <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                      <div class="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">当前 Provider</div>
                      <div class="mt-3 text-lg font-semibold text-slate-900">{{ webSearchProviderLabel }}</div>
                      <p class="mt-3 text-sm leading-6 text-slate-600">
                        实例只有在显式开启 Web Search 后，才会读取这里的组织级 Provider 与凭证；否则不会写入额外的 web_search 配置。
                      </p>
                    </div>
                  </div>

                  <div class="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">
                    <div class="font-medium text-slate-900">生效顺序</div>
                    <div class="mt-2">实例开启 Web Search 且组织覆盖启用并提供密钥时：优先使用组织级 {{ webSearchProviderLabel }} API Key。</div>
                    <div class="mt-1">实例开启 Web Search 但组织未覆盖时：回退到平台默认 Provider 与凭证。</div>
                    <div class="mt-1">实例未开启 Web Search 时：不会额外写入 web_search 配置。</div>
                  </div>
                </div>
              </div>
            </NSpin>
          </NCard>

          <NCard class="overflow-hidden">
            <template #header>
              <div class="flex items-center justify-between gap-3">
                <div>
                  <div class="font-medium text-gray-900">钉钉集成</div>
                  <div v-if="selectedOrg" class="text-sm text-gray-500">
                    为组织「{{ selectedOrg.name }}」配置钉钉登录与通讯录同步
                  </div>
                </div>
                <div class="flex flex-wrap gap-2">
                  <NButton
                    secondary
                    type="primary"
                    :disabled="!selectedOrgId"
                    :loading="dingtalkVerifying"
                    @click="handleVerifyDingtalk"
                  >
                    校验配置
                  </NButton>
                  <NButton
                    type="primary"
                    :disabled="!selectedOrgId"
                    :loading="dingtalkSyncing"
                    @click="handleSyncDingtalk"
                  >
                    同步通讯录
                  </NButton>
                </div>
              </div>
            </template>

            <NEmpty v-if="!selectedOrg" description="请先选择组织" />
            <NSpin v-else :show="dingtalkLoading">
              <div class="space-y-5">
                <div class="grid gap-3 md:grid-cols-3">
                  <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div class="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">登录状态</div>
                    <p class="mt-3 text-sm leading-6 text-slate-600">{{ dingtalkStatusMeta.description }}</p>
                  </div>
                  <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div class="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">登录策略</div>
                    <div class="mt-3 text-lg font-semibold text-slate-900">{{ dingtalkPolicyLabel }}</div>
                    <p class="mt-3 text-sm leading-6 text-slate-600">
                      {{ dingtalkForm.login_policy === 'auto_create_within_org' ? '允许员工先扫码进入组织，再由后续同步补齐部门和在职状态。' : '只有已完成同步或绑定的成员才允许扫码登录。' }}
                    </p>
                  </div>
                  <div class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
                    <div class="text-xs font-medium uppercase tracking-[0.12em] text-slate-400">最近同步</div>
                    <div class="mt-3 flex items-center gap-2">
                      <NTag
                        size="small"
                        :type="latestDingtalkJob?.status === 'success' ? 'success' : latestDingtalkJob?.status === 'partial_success' ? 'warning' : latestDingtalkJob?.status === 'failed' ? 'error' : 'default'"
                        :bordered="false"
                      >
                        {{ latestDingtalkJob?.status ?? '尚未同步' }}
                      </NTag>
                    </div>
                    <p class="mt-3 text-sm leading-6 text-slate-600">{{ latestDingtalkJobSummary }}</p>
                  </div>
                </div>

                <div class="grid gap-6 xl:grid-cols-[minmax(0,420px)_minmax(0,1fr)]">
                  <div class="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                    <div class="mb-4">
                      <div class="text-sm font-medium text-slate-900">组织级钉钉配置</div>
                      <div class="mt-1 text-sm text-slate-500">保存后可以校验配置，并按组织维度触发通讯录同步。</div>
                    </div>
                    <NForm label-placement="top">
                      <NFormItem label="AppKey">
                        <NInput v-model:value="dingtalkForm.app_key" placeholder="请输入钉钉应用 AppKey" />
                      </NFormItem>
                      <NFormItem label="AppSecret">
                        <NInput
                          v-model:value="dingtalkSecretInput"
                          type="password"
                          show-password-on="click"
                          :placeholder="dingtalkHasSecret ? '留空则保持现有密钥不变' : '请输入钉钉应用 AppSecret'"
                        />
                        <div v-if="dingtalkHasSecret" class="mt-2 text-xs text-gray-500">
                          当前已保存密钥：{{ dingtalkSecretMasked }}
                        </div>
                      </NFormItem>
                      <NFormItem label="Redirect URI">
                        <NInput v-model:value="dingtalkForm.redirect_uri" placeholder="http://soulstore.ciqtek.com/login" />
                      </NFormItem>
                      <NFormItem label="登录策略">
                        <NSelect
                          v-model:value="dingtalkForm.login_policy"
                          :options="dingtalkPolicyOptions"
                        />
                      </NFormItem>
                      <NFormItem label="Corp ID（可选）">
                        <NInput v-model:value="dingtalkForm.corp_id" placeholder="可留空，后续按企业信息补齐" />
                      </NFormItem>
                      <NFormItem>
                        <NButton type="primary" :loading="dingtalkSaving" @click="handleSaveDingtalk">
                          保存配置
                        </NButton>
                      </NFormItem>
                    </NForm>
                  </div>

                  <div class="space-y-4">
                    <div class="grid gap-3 md:grid-cols-2">
                      <div class="rounded-2xl border border-emerald-100 bg-emerald-50/70 p-4">
                        <div class="text-xs font-medium uppercase tracking-[0.12em] text-emerald-600">最近校验</div>
                        <div class="mt-3 text-lg font-semibold text-slate-900">{{ dingtalkLastVerifiedLabel }}</div>
                        <p class="mt-3 text-sm leading-6 text-slate-600">
                          {{ dingtalkLastVerifyResult.access_token_received ? '已成功拿到应用 access token，可以继续做通讯录同步。' : '尚未完成有效校验，建议在保存配置后先执行一次校验。' }}
                        </p>
                      </div>
                      <div class="rounded-2xl border border-sky-100 bg-sky-50/70 p-4">
                        <div class="text-xs font-medium uppercase tracking-[0.12em] text-sky-600">同步提示</div>
                        <div class="mt-3 text-lg font-semibold text-slate-900">先校验，再同步</div>
                        <p class="mt-3 text-sm leading-6 text-slate-600">
                          首次接入建议按“保存配置 → 校验配置 → 同步通讯录 → 员工扫码登录”的顺序操作，离职和新员工变更也依赖后续同步更新。
                        </p>
                      </div>
                    </div>

                    <div class="rounded-2xl border border-slate-200 bg-slate-50 p-4 text-sm text-slate-600">
                      <div class="font-medium text-slate-900">当前说明</div>
                      <div class="mt-2">`synced_only`：仅允许已同步成员登录</div>
                      <div class="mt-1">`auto_create_within_org`：允许组织内自动建号登录</div>
                      <div class="mt-1">新员工未同步时，自动建号用户会被标记为“待同步补全”</div>
                    </div>

                    <div class="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm">
                      <div class="mb-3 flex items-center justify-between gap-3 px-1">
                        <div>
                          <div class="font-medium text-slate-900">同步记录</div>
                          <div class="text-sm text-slate-500">按时间倒序展示最近的钉钉同步结果</div>
                        </div>
                        <NTag size="small" :bordered="false">{{ dingtalkJobs.length }} 条</NTag>
                      </div>
                      <NDataTable
                        :columns="dingtalkJobColumns"
                        :data="dingtalkJobs"
                        :row-key="(row) => row.id"
                        :pagination="false"
                      />
                    </div>
                  </div>
                </div>
              </div>
            </NSpin>
          </NCard>

          <NCard>
            <template #header>
              <div class="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div class="font-medium text-gray-900">部门列表</div>
                  <div v-if="selectedOrg" class="text-sm text-gray-500">
                    {{ selectedOrg.name }} 的全部部门
                  </div>
                </div>

                <div class="flex flex-wrap items-center gap-3">
                  <NInput
                    v-model:value="deptSearch"
                    placeholder="搜索部门名称"
                    clearable
                    style="max-width: 240px"
                  />
                  <NButton
                    type="primary"
                    :disabled="!selectedOrgId"
                    @click="showDeptModal = true"
                  >
                    新增部门
                  </NButton>
                </div>
              </div>
            </template>

            <NEmpty v-if="!selectedOrg" description="请先选择组织" />

            <NSpin v-else :show="deptLoading">
              <NEmpty
                v-if="filteredDeptTree.length === 0"
                :description="deptSearch ? '没有匹配的部门' : `${selectedOrg.name} 下暂无部门`"
              />

              <NDataTable
                v-else
                :columns="deptColumns"
                :data="filteredDeptTree"
                :row-key="(row) => row.id"
                :default-expand-all="true"
              />
            </NSpin>
          </NCard>
        </div>
      </div>
    </NSpin>

    <NModal
      :show="showOrgModal"
      title="新增组织"
      preset="card"
      style="width: 400px"
      @update:show="onOrgModalShow"
    >
      <NForm label-placement="top">
        <NFormItem label="组织名称">
          <NInput v-model:value="newOrgName" placeholder="请输入组织名称" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreateOrg">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <NModal
      :show="showDeptModal"
      :title="selectedOrg ? `新增部门 · ${selectedOrg.name}` : '新增部门'"
      preset="card"
      style="width: 400px"
      @update:show="onDeptModalShow"
    >
      <NForm label-placement="top">
        <NFormItem label="所属组织">
          <NInput :value="selectedOrg?.name ?? ''" readonly />
        </NFormItem>
        <NFormItem label="部门名称">
          <NInput v-model:value="newDeptName" placeholder="请输入部门名称" />
        </NFormItem>
        <NFormItem>
          <NButton type="primary" :loading="createLoading" @click="handleCreateDept">创建</NButton>
        </NFormItem>
      </NForm>
    </NModal>

    <NModal
      :show="showSyncDetailModal"
      preset="card"
      style="width: min(960px, calc(100vw - 32px))"
      title="通讯录同步详情"
      @update:show="onSyncDetailModalShow"
    >
      <NSpin :show="syncDetailLoading">
        <template v-if="syncDetailJob">
          <div class="space-y-5">
            <div class="rounded-2xl border border-slate-200 bg-slate-50 p-4">
              <div class="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <div class="text-sm font-medium text-slate-900">{{ selectedOrg?.name || '当前组织' }}</div>
                  <div class="mt-1 text-sm text-slate-500">
                    {{ normalizeSyncSummary(syncDetailJob).stageLabel }}
                    <span class="mx-2">·</span>
                    {{ syncDetailJob.started_at ? formatDate(syncDetailJob.started_at) : '尚未开始' }}
                  </div>
                </div>
                <NTag :type="syncJobStatusType(syncDetailJob.status)" :bordered="false">
                  {{ syncDetailJob.status }}
                </NTag>
              </div>
              <div class="mt-4">
                <NProgress
                  type="line"
                  :percentage="normalizeSyncSummary(syncDetailJob).progressPercent"
                  :processing="syncDetailJob.status === 'pending' || syncDetailJob.status === 'running'"
                />
              </div>
            </div>

            <NDescriptions bordered label-placement="left" :column="2">
              <NDescriptionsItem label="同步阶段">{{ normalizeSyncSummary(syncDetailJob).stageLabel }}</NDescriptionsItem>
              <NDescriptionsItem label="开始时间">{{ syncDetailJob.started_at ? formatDate(syncDetailJob.started_at) : '-' }}</NDescriptionsItem>
              <NDescriptionsItem label="结束时间">{{ syncDetailJob.finished_at ? formatDate(syncDetailJob.finished_at) : '-' }}</NDescriptionsItem>
              <NDescriptionsItem label="摘要">{{ describeSyncJob(syncDetailJob) }}</NDescriptionsItem>
            </NDescriptions>

            <NAlert
              v-if="syncDetailJob.error_message"
              type="error"
              :show-icon="true"
              title="同步失败"
            >
              {{ syncDetailJob.error_message }}
            </NAlert>

            <div class="grid gap-4 xl:grid-cols-2">
              <div class="rounded-2xl border border-slate-200 bg-white p-4">
                <div class="mb-3 flex items-center justify-between gap-2">
                  <div class="font-medium text-slate-900">部门变更</div>
                  <NTag size="small" :bordered="false">
                    {{ normalizeSyncSummary(syncDetailJob).departmentsCreated + normalizeSyncSummary(syncDetailJob).departmentsUpdated + normalizeSyncSummary(syncDetailJob).departmentsMarkedRemoved }}
                  </NTag>
                </div>
                <div class="space-y-3 text-sm text-slate-600">
                  <div>
                    <div class="font-medium text-slate-800">新增</div>
                    <div class="mt-1 flex flex-wrap gap-2">
                      <NTag
                        v-for="item in normalizeSyncSummary(syncDetailJob).departmentSamples.created || []"
                        :key="`dept-created-${String(item.remote_id)}`"
                        size="small"
                        type="success"
                        :bordered="false"
                      >
                        {{ formatSyncSampleLabel(item) }}
                      </NTag>
                      <span v-if="(normalizeSyncSummary(syncDetailJob).departmentSamples.created || []).length === 0" class="text-slate-400">无</span>
                    </div>
                  </div>
                  <div>
                    <div class="font-medium text-slate-800">更新</div>
                    <div class="mt-1 flex flex-wrap gap-2">
                      <NTag
                        v-for="item in normalizeSyncSummary(syncDetailJob).departmentSamples.updated || []"
                        :key="`dept-updated-${String(item.remote_id)}`"
                        size="small"
                        type="info"
                        :bordered="false"
                      >
                        {{ formatSyncSampleLabel(item) }}
                      </NTag>
                      <span v-if="(normalizeSyncSummary(syncDetailJob).departmentSamples.updated || []).length === 0" class="text-slate-400">无</span>
                    </div>
                  </div>
                  <div>
                    <div class="font-medium text-slate-800">移除标记</div>
                    <div class="mt-1 flex flex-wrap gap-2">
                      <NTag
                        v-for="item in normalizeSyncSummary(syncDetailJob).departmentSamples.removed || []"
                        :key="`dept-removed-${String(item.remote_id)}`"
                        size="small"
                        type="warning"
                        :bordered="false"
                      >
                        {{ formatSyncSampleLabel(item) }}
                      </NTag>
                      <span v-if="(normalizeSyncSummary(syncDetailJob).departmentSamples.removed || []).length === 0" class="text-slate-400">无</span>
                    </div>
                  </div>
                </div>
              </div>

              <div class="rounded-2xl border border-slate-200 bg-white p-4">
                <div class="mb-3 flex items-center justify-between gap-2">
                  <div class="font-medium text-slate-900">成员变更</div>
                  <NTag size="small" :bordered="false">
                    {{ normalizeSyncSummary(syncDetailJob).usersCreated + normalizeSyncSummary(syncDetailJob).usersUpdated + normalizeSyncSummary(syncDetailJob).usersMarkedRemoved }}
                  </NTag>
                </div>
                <div class="space-y-3 text-sm text-slate-600">
                  <div>
                    <div class="font-medium text-slate-800">新增</div>
                    <div class="mt-1 flex flex-wrap gap-2">
                      <NTag
                        v-for="item in normalizeSyncSummary(syncDetailJob).userSamples.created || []"
                        :key="`user-created-${String(item.remote_id)}`"
                        size="small"
                        type="success"
                        :bordered="false"
                      >
                        {{ formatSyncSampleLabel(item) }}
                      </NTag>
                      <span v-if="(normalizeSyncSummary(syncDetailJob).userSamples.created || []).length === 0" class="text-slate-400">无</span>
                    </div>
                  </div>
                  <div>
                    <div class="font-medium text-slate-800">更新</div>
                    <div class="mt-1 flex flex-wrap gap-2">
                      <NTag
                        v-for="item in normalizeSyncSummary(syncDetailJob).userSamples.updated || []"
                        :key="`user-updated-${String(item.remote_id)}`"
                        size="small"
                        type="info"
                        :bordered="false"
                      >
                        {{ formatSyncSampleLabel(item) }}
                      </NTag>
                      <span v-if="(normalizeSyncSummary(syncDetailJob).userSamples.updated || []).length === 0" class="text-slate-400">无</span>
                    </div>
                  </div>
                  <div>
                    <div class="font-medium text-slate-800">移除标记</div>
                    <div class="mt-1 flex flex-wrap gap-2">
                      <NTag
                        v-for="item in normalizeSyncSummary(syncDetailJob).userSamples.removed || []"
                        :key="`user-removed-${String(item.remote_id)}`"
                        size="small"
                        type="warning"
                        :bordered="false"
                      >
                        {{ formatSyncSampleLabel(item) }}
                      </NTag>
                      <span v-if="(normalizeSyncSummary(syncDetailJob).userSamples.removed || []).length === 0" class="text-slate-400">无</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div class="grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
              <div class="rounded-2xl border border-slate-200 bg-white p-4">
                <div class="mb-3 font-medium text-slate-900">同步过程</div>
                <NTimeline>
                  <NTimelineItem
                    v-for="(item, index) in normalizeSyncSummary(syncDetailJob).timeline"
                    :key="`${index}-${String(item.at || '')}`"
                    :type="String(item.level || 'info') === 'error' ? 'error' : String(item.level || 'info') === 'warning' ? 'warning' : 'success'"
                    :title="String(item.title || '-')"
                    :time="item.at ? formatDate(String(item.at)) : ''"
                  >
                    {{ String(item.message || '') }}
                  </NTimelineItem>
                </NTimeline>
              </div>

              <div class="rounded-2xl border border-slate-200 bg-white p-4">
                <div class="mb-3 font-medium text-slate-900">异常明细</div>
                <div class="space-y-2 text-sm text-slate-600">
                  <NAlert
                    v-for="(item, index) in normalizeSyncSummary(syncDetailJob).errors"
                    :key="`${index}-${String(item.type || 'error')}`"
                    type="error"
                    :show-icon="false"
                  >
                    <div class="font-medium">{{ String(item.type || 'error') }}</div>
                    <div class="mt-1">{{ String(item.detail || item.name || '-') }}</div>
                  </NAlert>
                  <div v-if="normalizeSyncSummary(syncDetailJob).errors.length === 0" class="text-slate-400">
                    无异常记录
                  </div>
                </div>
              </div>
            </div>
          </div>
        </template>
      </NSpin>
    </NModal>
  </div>
</template>
