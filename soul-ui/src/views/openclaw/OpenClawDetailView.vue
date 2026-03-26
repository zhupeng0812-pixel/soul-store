<script setup lang="ts">
import { ref, computed, onMounted, onUnmounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NButton,
  NCard,
  NDescriptions,
  NDescriptionsItem,
  NSpace,
  NSpin,
  NTag,
  NCode,
  NSteps,
  NStep,
  NAlert,
  NTabs,
  NTabPane,
  NInput,
  NSelect,
  NCheckbox,
  NRadio,
  NRadioGroup,
  NDivider,
  NModal,
  NPopover,
  NSwitch,
  useMessage,
  useDialog,
} from 'naive-ui'
import {
  getOpenClawInstance,
  deployOpenClawInstance,
  stopOpenClawInstance,
  restartOpenClawInstance,
  getOpenClawInstanceLogs,
  patchOpenClawInstance,
  getDeployLogs,
} from '../../api/openclaw'
import { listOpenClawImages } from '../../api/openclawImages'
import { listSouls } from '../../api/souls'
import { deleteShell } from '../../api/shells'
import { getInstanceModels, setInstanceModels, listModels } from '../../api/models'
import { listProviders } from '../../api/modelProviders'
import { listLLMModelRoutes, type LLMModelRouteResponse } from '../../api/llmGateway'
import { useAuthStore } from '../../stores/auth'
import type {
  OpenClawInstanceResponse, SoulListResponse, DeployLogResponse,
  ModelResponse, ModelProviderResponse, InstanceModelResponse, OpenClawImageResponse,
} from '../../types'
import { formatDate } from '../../utils/format'
import { canManageOpenClaw } from '../../utils/permission'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import OpenClawFileManager from '../../components/OpenClawFileManager.vue'
import OpenClawChannelConfigPanel from '../../components/OpenClawChannelConfigPanel.vue'
import OpenClawJsonEditor from '../../components/OpenClawJsonEditor.vue'
import InstanceStatsCard from '../../components/monitoring/InstanceStatsCard.vue'
import {
  buildLocalManualAttachCommand,
  buildLocalManualBridgeSnippet,
  buildLocalManualSyncCommand,
  buildSoulAgentLoginCommand,
  canChatWithOpenClawInstance,
  formatChatReadyBlockers,
  getOpenClawSourceLabel,
  isLocalManualInstance,
} from './openclawLocalManual'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const auth = useAuthStore()

const instanceId = route.params.id as string
const instance = ref<OpenClawInstanceResponse | null>(null)
const loading = ref(true)
const actionLoading = ref(false)
const logs = ref('')
const logsLoading = ref(false)
const pollTimer = ref<number | null>(null)

// Name editing
const editingName = ref(false)
const editNameValue = ref('')
const nameSaveLoading = ref(false)

// Soul binding editing
const editingSoul = ref(false)
const editSoulValue = ref<string | null>(null)
const soulSaveLoading = ref(false)
const soulList = ref<SoulListResponse[]>([])
const soulOptions = computed(() =>
  [
    { label: '（不绑定）', value: '' },
    ...soulList.value.map((s) => ({ label: s.name, value: s.id })),
  ]
)
const managedSoulFilesLabel = 'SOUL.md / IDENTITY.md / USER.md / AGENTS.md / BOOTSTRAP.md / TOOLS.md / HEARTBEAT.md / MEMORY.md'
const soulRebindRedeployNotice = `灵魂绑定已更新；下一次重新部署会用新灵魂覆盖当前实例本地的 ${managedSoulFilesLabel}。`

// Image editing
const editingImage = ref(false)
const editImageValue = ref<string | null>(null)
const imageSaveLoading = ref(false)
const imageList = ref<OpenClawImageResponse[]>([])
const sourceTypeLabel = {
  registry: '仓库镜像',
  uploaded_archive: '上传归档',
  remote_archive: '远端归档',
} as const
const currentImageRefLabel = computed(() =>
  instance.value?.image_source_type === 'registry' ? '镜像引用' : '加载后镜像名',
)
const imageOptions = computed(() => {
  const options = imageList.value.map((image) => ({
    label: `${image.name} · ${sourceTypeLabel[image.source_type]}`,
    value: image.id,
  }))
  if (
    instance.value?.image_id
    && !imageList.value.some((image) => image.id === instance.value?.image_id)
  ) {
    options.unshift({
      label: `${instance.value.image_name || '当前镜像'} · ${sourceTypeLabel[(instance.value.image_source_type || 'registry') as keyof typeof sourceTypeLabel]}`,
      value: instance.value.image_id,
    })
  }
  return options
})

const redeployNotice = ref('')
const llmModeSaving = ref(false)
const llmAccessMode = computed(() => instance.value?.llm_access_mode || 'gateway')

async function updateLlmAccessMode(value: 'gateway' | 'direct') {
  if (!instance.value) return
  llmModeSaving.value = true
  try {
    const updated = await patchOpenClawInstance(instanceId, { llm_access_mode: value })
    instance.value = updated
    redeployNotice.value = 'LLM 接入模式已更新，实例需重新部署才能生效。'
    message.success(value === 'gateway' ? '已切换到平台网关模式' : '已切换到直连模式')
  } catch {
    message.error('切换 LLM 接入模式失败')
  } finally {
    llmModeSaving.value = false
  }
}

// ── Model Config Tab ─────────────────────────────────────────
const instanceModels = ref<InstanceModelResponse[]>([])
const catalogModels = ref<ModelResponse[]>([])
const catalogProviders = ref<ModelProviderResponse[]>([])
const gatewayRoutes = ref<LLMModelRouteResponse[]>([])
const modelsLoading = ref(false)
const modelsSaving = ref(false)
const showAddModelModal = ref(false)

// Selected model IDs for adding
const pendingChecked = ref<Set<string>>(new Set())
const pendingDefault = ref<string>('')

const enabledGatewayRoutes = computed(() =>
  gatewayRoutes.value.filter((route) => route.enabled && !!route.model_id),
)

const gatewayRouteByModelId = computed(() => {
  const map = new Map<string, LLMModelRouteResponse>()
  for (const model of catalogModels.value) {
    const matches = enabledGatewayRoutes.value.filter((route) => route.model_id === model.id)
    if (!matches.length) continue
    const preferred = matches.find((route) => route.published_name === model.full_name) || matches[0]
    if (preferred) {
      map.set(model.id, preferred)
    }
  }
  return map
})

const visibleCatalogModels = computed(() => {
  const enabledModels = catalogModels.value.filter((model) => model.enabled)
  if (llmAccessMode.value !== 'gateway') {
    return enabledModels
  }
  return enabledModels.filter((model) => gatewayRouteByModelId.value.has(model.id))
})

const modelsByProvider = computed(() => {
  const map = new Map<string, { provider: ModelProviderResponse; models: ModelResponse[] }>()
  for (const p of catalogProviders.value) {
    map.set(p.id, { provider: p, models: [] })
  }
  for (const m of visibleCatalogModels.value) {
    const entry = map.get(m.provider_id)
    if (entry) entry.models.push(m)
  }
  return [...map.values()].filter((e) => e.models.length > 0)
})

const currentModelIds = computed(() => new Set(instanceModels.value.map((im) => im.model!.id)))

const addablePending = computed(() =>
  modelsByProvider.value.map(({ provider, models }) => ({
    provider,
    models: models.filter((m) => !currentModelIds.value.has(m.id)),
  })).filter((g) => g.models.length > 0)
)

function getGatewayRoute(modelId: string): LLMModelRouteResponse | undefined {
  return gatewayRouteByModelId.value.get(modelId)
}

async function loadInstanceModels() {
  modelsLoading.value = true
  try {
    instanceModels.value = await getInstanceModels(instanceId)
  } catch { /* ignore */ }
  finally { modelsLoading.value = false }
}

async function openAddModelModal() {
  pendingChecked.value = new Set()
  pendingDefault.value = ''
  if (!catalogModels.value.length) {
    const [models, providers, routes] = await Promise.all([
      listModels({ enabled: true }),
      listProviders({ enabled: true }),
      listLLMModelRoutes().catch(() => [] as LLMModelRouteResponse[]),
    ])
    catalogModels.value = models
    catalogProviders.value = providers
    gatewayRoutes.value = routes
  } else if (!gatewayRoutes.value.length) {
    gatewayRoutes.value = await listLLMModelRoutes().catch(() => [] as LLMModelRouteResponse[])
  }
  showAddModelModal.value = true
}

async function confirmAddModels() {
  if (!pendingChecked.value.size) {
    message.warning('请至少选择一个模型')
    return
  }
  modelsSaving.value = true
  try {
    const existing = instanceModels.value.map((im) => ({
      model_id: im.model!.id,
      is_default: im.is_default,
      api_key: null,
      config: im.config || {},
    }))
    const added = [...pendingChecked.value].map((id) => ({
      model_id: id,
      is_default: pendingDefault.value === id,
      api_key: null as string | null,
      config: {},
    }))
    // If a new model is set as default, clear old defaults
    const hasNewDefault = !!pendingDefault.value
    const merged = [
      ...existing.map((e) => ({ ...e, is_default: hasNewDefault ? false : e.is_default })),
      ...added,
    ]
    instanceModels.value = await setInstanceModels(instanceId, { models: merged })
    showAddModelModal.value = false
    message.success('模型已添加')
  } catch {
    message.error('保存失败')
  } finally {
    modelsSaving.value = false
  }
}

async function removeModel(modelRecordId: string) {
  modelsSaving.value = true
  try {
    const updated = instanceModels.value
      .filter((im) => im.model!.id !== modelRecordId)
      .map((im) => ({
        model_id: im.model!.id,
        is_default: im.is_default,
        api_key: null as string | null,
        config: im.config || {},
      }))
    instanceModels.value = await setInstanceModels(instanceId, { models: updated })
    message.success('已移除')
  } catch {
    message.error('移除失败')
  } finally {
    modelsSaving.value = false
  }
}

async function setDefaultModel(modelRecordId: string) {
  modelsSaving.value = true
  try {
    const updated = instanceModels.value.map((im) => ({
      model_id: im.model!.id,
      is_default: im.model!.id === modelRecordId,
      api_key: null as string | null,
      config: im.config || {},
    }))
    instanceModels.value = await setInstanceModels(instanceId, { models: updated })
    message.success('默认模型已更新，请重新部署生效')
  } catch {
    message.error('设置失败')
  } finally {
    modelsSaving.value = false
  }
}

// Browser enabled
const browserEnabled = computed(() => {
  const provision = instance.value?.provision as Record<string, any> | null
  return provision?.openclaw_settings?.agent_defaults?.browser_enabled ?? false
})
const browserSaving = ref(false)
const kimiWebSearchEnabled = computed(() => {
  const provision = instance.value?.provision as Record<string, any> | null
  return provision?.openclaw_settings?.runtime?.kimi_web_search_enabled ?? false
})
const kimiWebSearchSaving = ref(false)

async function toggleBrowser(val: boolean) {
  browserSaving.value = true
  try {
    const updated = await patchOpenClawInstance(instanceId, { browser_enabled: val })
    instance.value = updated
    redeployNotice.value = '浏览器设置已更新，实例需重新部署才能生效。'
    message.success(val ? '浏览器已开启' : '浏览器已关闭')
  } catch {
    message.error('保存失败')
  } finally {
    browserSaving.value = false
  }
}

async function toggleKimiWebSearch(val: boolean) {
  kimiWebSearchSaving.value = true
  try {
    const updated = await patchOpenClawInstance(instanceId, { kimi_web_search_enabled: val })
    instance.value = updated
    redeployNotice.value = 'Kimi Web Search 设置已更新，实例需重新部署才能生效。'
    message.success(val ? '已为实例启用 Kimi Web Search' : '已关闭实例级 Kimi Web Search')
  } catch {
    message.error('保存失败')
  } finally {
    kimiWebSearchSaving.value = false
  }
}

// Model reorder
async function moveModel(index: number, direction: 'up' | 'down') {
  const list = [...instanceModels.value]
  const targetIdx = direction === 'up' ? index - 1 : index + 1
  if (targetIdx < 0 || targetIdx >= list.length) return
  const current = list[index]
  const target = list[targetIdx]
  if (current == null || target == null) return
  list[index] = target
  list[targetIdx] = current
  modelsSaving.value = true
  try {
    const items = list.map((im) => ({
      model_id: im.model!.id,
      is_default: im.is_default,
      api_key: null as string | null,
      config: im.config || {},
    }))
    instanceModels.value = await setInstanceModels(instanceId, { models: items })
    message.success('模型顺序已更新，重新部署后生效')
  } catch {
    message.error('排序失败')
  } finally {
    modelsSaving.value = false
  }
}

// Deploy logs
const deployLogs = ref<DeployLogResponse[]>([])
const deployLogsLoading = ref(false)
const deployLogsPollTimer = ref<number | null>(null)
const activeTab = ref('overview')

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: 'OpenClaw 实例', path: '/openclaw' },
  { label: '实例详情' },
]
const canManageInstance = computed(() => canManageOpenClaw(auth.user))
const localManualMode = computed(() => isLocalManualInstance(instance.value))
const sourceLabel = computed(() => getOpenClawSourceLabel(instance.value?.source, instance.value?.ecs_id))
const chatReadyBlockerLabels = computed(() => formatChatReadyBlockers(instance.value?.chat_ready_blockers))
const loginCommand = computed(() => buildSoulAgentLoginCommand())
const attachCommand = computed(() =>
  instance.value ? buildLocalManualAttachCommand(instance.value.id) : '',
)
const syncCommand = computed(() =>
  instance.value ? buildLocalManualSyncCommand(instance.value.id, instance.value.soul_id) : '',
)
const bridgeSnippet = computed(() =>
  instance.value ? buildLocalManualBridgeSnippet(instance.value.id, instance.value.bridge_token) : '',
)

function deployStatusType(s: string): 'success' | 'error' | 'warning' | 'info' | 'default' {
  if (s === 'online') return 'success'
  if (s === 'needs_redeploy') return 'warning'
  if (s === 'deployed' || s === 'connecting') return 'info'
  if (s === 'deploying' || s === 'configuring') return 'warning'
  if (s === 'failed') return 'error'
  return 'default'
}

const deployStatusLabel: Record<string, string> = {
  pending: '未部署',
  configuring: '配置中',
  deploying: '部署中',
  deployed: '已部署',
  connecting: '连接中',
  online: '在线',
  needs_redeploy: '待重部署',
  failed: '失败',
  stopped: '已停止',
}

const DEPLOY_STAGES = ['pending', 'configuring', 'deploying', 'deployed', 'connecting', 'online'] as const

const deployStepCurrent = computed(() => {
  const s = instance.value?.deploy_status || 'pending'
  if (s === 'failed') return -1
  if (s === 'stopped') return 0
  const idx = DEPLOY_STAGES.indexOf(s as (typeof DEPLOY_STAGES)[number])
  return idx >= 0 ? idx + 1 : 1
})

const deployStepStatus = computed<'process' | 'error' | 'finish'>(() => {
  const s = instance.value?.deploy_status || 'pending'
  if (s === 'failed') return 'error'
  if (s === 'online') return 'finish'
  return 'process'
})

const isDeploying = computed(() => {
  const s = instance.value?.deploy_status
  return s === 'configuring' || s === 'deploying' || s === 'connecting'
})

const deployError = computed(() => {
  if (instance.value?.deploy_status !== 'failed') return null
  const h = instance.value.health as Record<string, unknown> | null
  return (h?.error as string) || (h?.message as string) || null
})

async function refresh() {
  loading.value = true
  try {
    instance.value = await getOpenClawInstance(instanceId)
    ensureCurrentImageOption()
  } catch {
    message.error('加载失败')
  } finally {
    loading.value = false
  }
}

function ensureCurrentImageOption() {
  if (!instance.value?.image_id) return
  if (imageList.value.some((image) => image.id === instance.value?.image_id)) return
  imageList.value = [
    {
      id: instance.value.image_id,
      org_id: null,
      name: instance.value.image_name || '当前镜像',
      source_type: (instance.value.image_source_type || 'registry') as OpenClawImageResponse['source_type'],
      image_ref: instance.value.image_ref || '',
      archive_url: null,
      original_file_name: null,
      stored_path: null,
      file_size_bytes: null,
      file_sha256: null,
      note: '当前实例使用的镜像',
      uploaded_by: null,
      uploaded_by_name: null,
      is_builtin: false,
      enabled: false,
      instance_count: 0,
      created_at: instance.value.created_at,
      updated_at: instance.value.updated_at,
    },
    ...imageList.value,
  ]
}

function startPolling() {
  stopPolling()
  pollTimer.value = window.setInterval(async () => {
    try {
      instance.value = await getOpenClawInstance(instanceId)
      if (!isDeploying.value) stopPolling()
    } catch { /* ignore */ }
  }, 3000)
}

function stopPolling() {
  if (pollTimer.value) {
    clearInterval(pollTimer.value)
    pollTimer.value = null
  }
}

async function handleDeploy() {
  actionLoading.value = true
  try {
    instance.value = await deployOpenClawInstance(instanceId)
    message.success('部署已开始，正在后台执行')
    startPolling()
    activeTab.value = 'deploy-logs'
    await loadDeployLogs()
    startLogsPoll()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const detail = err.response?.data?.detail || '部署触发失败'
    dialog.error({
      title: '部署触发失败',
      content: detail,
      positiveText: '我知道了',
      style: { maxWidth: '600px' },
    })
    await refresh()
  } finally {
    actionLoading.value = false
  }
}

function handleStop() {
  dialog.warning({
    title: '确认停止',
    content: '停止后实例将不再运行，可随时重新部署启动。确定要停止吗？',
    positiveText: '停止',
    negativeText: '取消',
    onPositiveClick: async () => {
      actionLoading.value = true
      try {
        instance.value = await stopOpenClawInstance(instanceId)
        message.success('已停止')
        activeTab.value = 'deploy-logs'
        await loadDeployLogs()
        startLogsPoll()
      } catch (e: unknown) {
        const err = e as { response?: { data?: { detail?: string } } }
        dialog.error({
          title: '停止失败',
          content: err.response?.data?.detail || '操作失败',
          positiveText: '我知道了',
          style: { maxWidth: '600px' },
        })
      } finally {
        actionLoading.value = false
      }
    },
  })
}

function handleRestart() {
  dialog.warning({
    title: '确认重启',
    content: '重启将先停止再重新部署实例，过程中服务短暂不可用。确定要重启吗？',
    positiveText: '重启',
    negativeText: '取消',
    onPositiveClick: async () => {
      actionLoading.value = true
      try {
        instance.value = await restartOpenClawInstance(instanceId)
        message.success('已重启')
        startPolling()
        activeTab.value = 'deploy-logs'
        await loadDeployLogs()
        startLogsPoll()
      } catch (e: unknown) {
          const err = e as { response?: { data?: { detail?: string } } }
          dialog.error({
            title: '重启失败',
            content: err.response?.data?.detail || '操作失败',
            positiveText: '我知道了',
            style: { maxWidth: '600px' },
          })
        } finally {
          actionLoading.value = false
        }
      },
    })
}

async function loadDeployLogs() {
  deployLogsLoading.value = true
  try {
    deployLogs.value = await getDeployLogs(instanceId, 10)
  } catch {
    // ignore
  } finally {
    deployLogsLoading.value = false
  }
}

function stopLogsPoll() {
  if (deployLogsPollTimer.value) {
    clearInterval(deployLogsPollTimer.value)
    deployLogsPollTimer.value = null
  }
}

function startLogsPoll() {
  stopLogsPoll()
  deployLogsPollTimer.value = window.setInterval(async () => {
    await loadDeployLogs()
    if (!deployLogs.value.some((l) => l.status === 'running')) stopLogsPoll()
  }, 2000)
}

async function handleLoadLogs() {
  logsLoading.value = true
  try {
    logs.value = await getOpenClawInstanceLogs(instanceId, 200)
  } catch {
    message.error('获取日志失败')
  } finally {
    logsLoading.value = false
  }
}

function handleDelete() {
  dialog.warning({
    title: '确认删除',
    content: '确定要删除此 OpenClaw 实例吗？将同时停止运行中的容器。',
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteShell(instanceId)
        message.success('已删除')
        router.push('/openclaw')
      } catch (e: unknown) {
        const err = e as { response?: { data?: { detail?: string } } }
        message.error(err.response?.data?.detail ?? '删除失败')
      }
    },
  })
}

// Name editing
function startEditName() {
  if (!instance.value) return
  editNameValue.value = instance.value.name
  editingName.value = true
}

function cancelEditName() {
  editingName.value = false
}

async function saveName() {
  if (!editNameValue.value.trim()) {
    message.warning('名称不能为空')
    return
  }
  nameSaveLoading.value = true
  try {
    const updated = await patchOpenClawInstance(instanceId, { name: editNameValue.value.trim() })
    instance.value = updated
    editingName.value = false
    message.success('名称已更新')
  } catch {
    message.error('保存失败')
  } finally {
    nameSaveLoading.value = false
  }
}

// Soul binding editing
function startEditSoul() {
  if (!instance.value) return
  editSoulValue.value = instance.value.soul_id
  editingSoul.value = true
}

function cancelEditSoul() {
  editingSoul.value = false
}

async function saveSoul() {
  if (!instance.value) return

  const prevSoulId = instance.value.soul_id
  const soulId = editSoulValue.value && editSoulValue.value !== '' ? editSoulValue.value : null
  if (prevSoulId === soulId) {
    editingSoul.value = false
    return
  }

  const persistSoulBinding = async () => {
    soulSaveLoading.value = true
    try {
      const updated = await patchOpenClawInstance(instanceId, { soul_id: soulId })
      const soulChanged = prevSoulId !== updated.soul_id
      instance.value = updated
      editingSoul.value = false
      message.success('灵魂绑定已更新')
      if (soulChanged) {
        if (localManualMode.value) {
          redeployNotice.value = updated.soul_id
            ? '灵魂绑定已更新，请在本机重新执行 soul-agent sync，让首次同步状态重新达成一致。'
            : '灵魂绑定已更新，请检查本机 attach / sync 配置。'
        } else {
          redeployNotice.value = updated.soul_id ? soulRebindRedeployNotice : '灵魂绑定已更新，实例需重新部署才能生效。'
        }
      }
    } catch {
      message.error('保存失败')
    } finally {
      soulSaveLoading.value = false
    }
  }

  if (soulId) {
    dialog.warning({
      title: '确认切换灵魂',
      content: `保存后，下一次重新部署会用新灵魂覆盖当前实例本地的 ${managedSoulFilesLabel}。这些同名文件里的本地改动会被替换，确定继续吗？`,
      positiveText: '继续保存',
      negativeText: '取消',
      style: { maxWidth: '640px' },
      onPositiveClick: persistSoulBinding,
    })
    return
  }

  await persistSoulBinding()
}

function startEditImage() {
  if (!instance.value) return
  editImageValue.value = instance.value.image_id
  editingImage.value = true
}

function cancelEditImage() {
  editingImage.value = false
}

async function saveImage() {
  if (!editImageValue.value) {
    message.warning('请选择镜像')
    return
  }
  if (editImageValue.value === instance.value?.image_id) {
    editingImage.value = false
    return
  }
  imageSaveLoading.value = true
  try {
    const updated = await patchOpenClawInstance(instanceId, { image_id: editImageValue.value })
    instance.value = updated
    ensureCurrentImageOption()
    editingImage.value = false
    redeployNotice.value = 'OpenClaw 镜像已更新，实例需重新部署才能生效。'
    message.success('镜像已更新')
  } catch {
    message.error('保存失败')
  } finally {
    imageSaveLoading.value = false
  }
}

async function handleConfigUpdated(notice: string) {
  redeployNotice.value = notice
  await refresh()
}

onMounted(async () => {
  if (typeof route.query.tab === 'string' && route.query.tab.trim()) {
    activeTab.value = route.query.tab
  }
  await refresh()
  if (isDeploying.value) startPolling()
  if (canManageInstance.value) {
    try {
      const souls = await listSouls({ limit: 200 })
      soulList.value = souls.items
      if (!localManualMode.value) {
        imageList.value = await listOpenClawImages().catch(() => [] as OpenClawImageResponse[])
        ensureCurrentImageOption()
      }
    } catch { /* ignore */ }
    if (!localManualMode.value) {
      await loadDeployLogs()
      if (isDeploying.value || deployLogs.value.some((log) => log.status === 'running')) {
        startLogsPoll()
      }
      await loadInstanceModels()
    }
  }
})

onUnmounted(() => {
  stopPolling()
  stopLogsPoll()
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <template v-if="instance">
        <!-- Action bar + deploy status (merged into one row) -->
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div v-if="editingName" class="flex items-center gap-3">
            <NInput
              v-model:value="editNameValue"
              placeholder="实例名称"
              style="width: 280px"
              @keyup.enter="saveName"
              @keyup.escape="cancelEditName"
            />
            <NButton size="small" type="primary" :loading="nameSaveLoading" @click="saveName">保存</NButton>
            <NButton size="small" @click="cancelEditName">取消</NButton>
          </div>
          <div v-else class="flex items-center gap-2">
            <span class="text-base font-semibold text-gray-800 truncate">{{ instance.name }}</span>
            <NButton
              v-if="canManageInstance"
              text
              size="small"
              title="编辑名称"
              style="color: #9ca3af"
              @click="startEditName"
            >
              <svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
                <path d="M11 4H4a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2v-7" />
                <path d="M18.5 2.5a2.121 2.121 0 0 1 3 3L12 15l-4 1 1-4 9.5-9.5z" />
              </svg>
            </NButton>
            <NTag v-if="localManualMode" type="warning" size="small">
              {{ sourceLabel }}
            </NTag>
            <NPopover v-else trigger="hover" placement="bottom-start">
              <template #trigger>
                <NTag
                  :type="deployStatusType(instance.deploy_status)"
                  size="small"
                  style="cursor: default"
                >
                  {{ deployStatusLabel[instance.deploy_status] || instance.deploy_status }}
                </NTag>
              </template>
              <div style="min-width: 360px">
                <div class="text-xs text-gray-400 mb-2">部署进度</div>
                <NSteps
                  :current="deployStepCurrent"
                  :status="deployStepStatus"
                  size="small"
                >
                  <NStep title="待部署" />
                  <NStep title="生成配置" />
                  <NStep title="部署容器" />
                  <NStep title="已部署" />
                  <NStep title="Bridge 连接" />
                  <NStep title="在线" />
                </NSteps>
              </div>
            </NPopover>
          </div>
          <NSpace class="ml-auto" align="center">
            <NButton @click="router.push(`/chat/${instanceId}`)">聊天</NButton>
            <template v-if="canManageInstance">
              <template v-if="!localManualMode">
                <NButton type="primary" :loading="actionLoading" @click="handleDeploy">部署</NButton>
                <NButton :loading="actionLoading" @click="handleStop">停止</NButton>
                <NButton :loading="actionLoading" @click="handleRestart">重启</NButton>
              </template>
              <NButton type="error" @click="handleDelete">删除</NButton>
            </template>
          </NSpace>
        </div>

        <!-- Deploy failure / stopped alerts -->
        <NAlert
          v-if="localManualMode && !canChatWithOpenClawInstance(instance)"
          type="warning"
          title="本地实例尚未就绪"
        >
          当前实例还不能进入聊天。阻塞项：
          {{ chatReadyBlockerLabels.join('、') || '请先在本机完成 attach / sync / bridge 连接' }}。
        </NAlert>
        <NAlert
          v-if="instance.deploy_status === 'failed' && deployError && canManageInstance"
          type="error"
          title="部署失败"
        >
          {{ deployError }}
        </NAlert>
        <NAlert
          v-else-if="instance.deploy_status === 'failed'"
          type="error"
          title="部署失败"
        >
          <template v-if="canManageInstance">
            部署过程出错。请查看下方容器日志获取详细信息，或点击「部署」重试。
          </template>
          <template v-else>
            当前实例部署异常，请联系管理员检查部署日志并重新处理。
          </template>
        </NAlert>
        <NAlert
          v-if="instance.deploy_status === 'stopped'"
          type="warning"
          title="已停止"
        >
          <template v-if="canManageInstance">
            实例已停止运行。点击「部署」重新启动。
          </template>
          <template v-else>
            实例当前已停止，请联系管理员重新启动或重新部署。
          </template>
        </NAlert>

        <!-- Soul-changed redeploy alert -->
        <NAlert
          v-if="redeployNotice && canManageInstance"
          type="warning"
          class="mt-2"
          title="配置已更新"
          closable
          @close="redeployNotice = ''"
        >
          {{ redeployNotice }}
          <NButton v-if="!localManualMode" size="small" type="primary" :loading="actionLoading" class="ml-3" @click="handleDeploy">
            立即部署
          </NButton>
        </NAlert>

        <!-- Tabs: 概览 / 模型配置 / 渠道配置 / openclaw.json / 文件管理 / 容器日志 / 部署历史 -->
        <NTabs v-model:value="activeTab" type="line">
          <!-- Overview Tab -->
          <NTabPane name="overview" tab="概览">
            <!-- 实例运行状态快照：仅在实例在线时有意义 -->
            <InstanceStatsCard
              v-if="instance.deploy_status === 'online'"
              :instance-id="instanceId"
              title="实例状态快照"
              class="mb-4"
            />
            <NCard
              v-else
              title="实例状态快照"
              size="small"
              class="mb-4"
            >
              <span class="text-sm text-gray-400">实例未在线，快照数据在部署并连接后可见。</span>
            </NCard>

            <NCard title="基本信息">
              <NDescriptions :column="2" label-placement="left" bordered>
                <NDescriptionsItem label="ID">{{ instance.id }}</NDescriptionsItem>
                <NDescriptionsItem label="名称">{{ instance.name }}</NDescriptionsItem>
                <NDescriptionsItem label="实例来源">
                  <NTag :type="localManualMode ? 'warning' : 'success'" size="small">
                    {{ sourceLabel }}
                  </NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="部署状态">
                  <NTag :type="deployStatusType(instance.deploy_status)" size="small">
                    {{ deployStatusLabel[instance.deploy_status] || instance.deploy_status }}
                  </NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="聊天就绪">
                  <NTag :type="canChatWithOpenClawInstance(instance) ? 'success' : 'warning'" size="small">
                    {{ canChatWithOpenClawInstance(instance) ? '可聊天' : '待就绪' }}
                  </NTag>
                  <div v-if="localManualMode && chatReadyBlockerLabels.length" class="mt-1 text-xs text-amber-600">
                    {{ chatReadyBlockerLabels.join('、') }}
                  </div>
                </NDescriptionsItem>
                <NDescriptionsItem label="Bridge 连接">
                  <NTag :type="instance.bridge_connected ? 'success' : 'default'" size="small">
                    {{ instance.bridge_connected ? '在线' : '离线' }}
                  </NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="soul-agent 状态">
                  <NTag
                    :type="instance.soul_agent_status === 'online' ? 'success' : instance.soul_agent_status ? 'warning' : 'default'"
                    size="small"
                  >
                    <span class="mr-1">{{ instance.soul_agent_status === 'online' ? '●' : '○' }}</span>
                    {{ instance.soul_agent_status === 'online' ? '在线' : instance.soul_agent_status || '未知' }}
                  </NTag>
                </NDescriptionsItem>
                <NDescriptionsItem label="soul-agent 最后同步">
                  {{ instance.soul_agent_last_sync ? formatDate(instance.soul_agent_last_sync) : '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem label="平台 OS">
                  {{ instance.platform_os || '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem v-if="!localManualMode" label="ECS ID">
                  <span
                    v-if="instance.ecs_id && canManageInstance"
                    class="cursor-pointer text-blue-600 hover:underline"
                    @click="router.push(`/ecs/${instance.ecs_id}`)"
                  >
                    {{ instance.ecs_id }}
                  </span>
                  <span v-else>{{ instance.ecs_id || '—' }}</span>
                </NDescriptionsItem>
                <NDescriptionsItem label="灵魂">
                  <div class="flex items-center gap-2">
                    <template v-if="!editingSoul">
                      <span
                        v-if="instance.soul_id"
                        class="cursor-pointer text-blue-600 hover:underline"
                        @click="router.push(`/souls/${instance.soul_id}`)"
                      >
                        {{ instance.soul_id }}
                      </span>
                      <span v-else class="text-gray-400">—</span>
                      <NButton v-if="canManageInstance" size="tiny" @click="startEditSoul">更换</NButton>
                    </template>
                    <template v-else>
                      <NSelect
                        v-model:value="editSoulValue"
                        :options="soulOptions"
                        placeholder="选择灵魂"
                        clearable
                        filterable
                        style="width: 220px"
                      />
                      <NButton size="tiny" type="primary" :loading="soulSaveLoading" @click="saveSoul">确定</NButton>
                      <NButton size="tiny" @click="cancelEditSoul">取消</NButton>
                    </template>
                  </div>
                  <div v-if="editingSoul && canManageInstance" class="mt-1 text-xs text-orange-500">
                    {{ localManualMode ? '更换灵魂后，请在本机重新执行 soul-agent sync。' : '更换灵魂后需重新部署才能生效' }}
                  </div>
                </NDescriptionsItem>
                <NDescriptionsItem v-if="!localManualMode" label="OpenClaw 镜像">
                  <div class="flex items-center gap-2">
                    <template v-if="!editingImage">
                      <span>{{ instance.image_name || '—' }}</span>
                      <NTag v-if="instance.image_source_type" size="small">
                        {{ sourceTypeLabel[instance.image_source_type] }}
                      </NTag>
                      <NButton v-if="canManageInstance" size="tiny" @click="startEditImage">更换</NButton>
                    </template>
                    <template v-else>
                      <NSelect
                        v-model:value="editImageValue"
                        :options="imageOptions"
                        placeholder="选择镜像"
                        style="width: 280px"
                      />
                      <NButton size="tiny" type="primary" :loading="imageSaveLoading" @click="saveImage">确定</NButton>
                      <NButton size="tiny" @click="cancelEditImage">取消</NButton>
                    </template>
                  </div>
                  <div class="mt-1 text-xs text-gray-500">
                    {{ currentImageRefLabel }}：{{ instance.image_ref || '—' }}
                  </div>
                </NDescriptionsItem>
                <NDescriptionsItem v-if="!localManualMode" label="LLM 接入模式">
                  <div class="flex flex-col gap-2">
                    <div class="flex items-center gap-2">
                      <NTag :type="instance.llm_access_mode === 'gateway' ? 'success' : 'warning'" size="small">
                        {{ instance.llm_access_mode === 'gateway' ? '平台网关' : '直连 Provider' }}
                      </NTag>
                    </div>
                    <div class="text-xs text-gray-500">
                      client key：{{ instance.llm_client_key_id ? `${instance.llm_client_key_id.slice(0, 8)}…` : '未绑定' }}
                    </div>
                    <div v-if="canManageInstance" class="text-xs text-gray-400">
                      可在“模型配置”页签中切换接入模式。
                    </div>
                  </div>
                </NDescriptionsItem>
                <NDescriptionsItem v-if="!localManualMode" label="LLM 同步状态">
                  <div class="space-y-1 text-sm">
                    <div>
                      {{ instance.llm_last_synced_at ? formatDate(instance.llm_last_synced_at) : '尚未同步' }}
                    </div>
                    <div v-if="instance.llm_sync_error" class="text-xs text-rose-500">
                      {{ instance.llm_sync_error }}
                    </div>
                    <div v-else class="text-xs text-gray-400">
                      {{ instance.llm_access_mode === 'gateway' ? '网关配置已纳入实例运行时文件' : '直连模式下不跟踪网关同步' }}
                    </div>
                  </div>
                </NDescriptionsItem>
                <NDescriptionsItem v-if="!localManualMode" label="模型提供商">
                  {{ instance.model_provider || '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem v-if="!localManualMode" label="模型名称">
                  {{ instance.model_name || '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem label="部署时间">
                  {{ instance.deployed_at ? formatDate(instance.deployed_at) : '—' }}
                </NDescriptionsItem>
                <NDescriptionsItem label="创建时间">
                  {{ formatDate(instance.created_at) }}
                </NDescriptionsItem>
              </NDescriptions>
            </NCard>

            <NCard v-if="localManualMode" title="本机接入指引" class="mt-4">
              <div class="space-y-4">
                <NAlert type="info">
                  Core 只保存实例身份、Soul 绑定和 ready 状态。本机需要自己完成 `soul-agent attach`、首次 Soul 同步，以及 `soul-bridge-plugin` 到 Core 的 bridge 连接。
                </NAlert>

                <NDescriptions :column="1" label-placement="left" bordered>
                  <NDescriptionsItem label="instance_id">{{ instance.id }}</NDescriptionsItem>
                  <NDescriptionsItem label="soul_id">{{ instance.soul_id || '—' }}</NDescriptionsItem>
                  <NDescriptionsItem label="bridge_token">{{ instance.bridge_token || '—' }}</NDescriptionsItem>
                </NDescriptions>

                <div class="space-y-2">
                  <div class="text-sm font-medium text-slate-700">1. 登录 soul-agent</div>
                  <NCode :code="loginCommand" language="bash" style="white-space: pre-wrap" />
                </div>

                <div class="space-y-2">
                  <div class="text-sm font-medium text-slate-700">2. 认领这个实例</div>
                  <NCode :code="attachCommand" language="bash" style="white-space: pre-wrap" />
                </div>

                <div class="space-y-2">
                  <div class="text-sm font-medium text-slate-700">3. 启动首次 Soul 同步</div>
                  <NCode :code="syncCommand" language="bash" style="white-space: pre-wrap" />
                </div>

                <div class="space-y-2">
                  <div class="text-sm font-medium text-slate-700">4. 配置 soul-bridge-plugin</div>
                  <NCode :code="bridgeSnippet" language="json" style="white-space: pre-wrap" />
                </div>
              </div>
            </NCard>
          </NTabPane>

          <!-- Model Config Tab -->
          <NTabPane v-if="canManageInstance && !localManualMode" name="models" tab="模型配置">
            <NCard title="LLM 接入模式" size="small" class="mb-3">
              <div class="space-y-3">
                <div class="flex flex-wrap items-center gap-3">
                  <NRadioGroup
                    :value="llmAccessMode"
                    :disabled="llmModeSaving"
                    @update:value="updateLlmAccessMode"
                  >
                    <NSpace>
                      <NRadio value="gateway">平台网关</NRadio>
                      <NRadio value="direct">直连 Provider</NRadio>
                    </NSpace>
                  </NRadioGroup>
                  <NTag :type="llmAccessMode === 'gateway' ? 'success' : 'warning'" size="small">
                    {{ llmAccessMode === 'gateway' ? '统一走 Core Gateway' : '实例直连 Provider' }}
                  </NTag>
                </div>
                <div class="grid gap-2 text-xs text-gray-500 md:grid-cols-2">
                  <div>
                    当前模式说明：{{ llmAccessMode === 'gateway' ? '模型列表只展示已发布且启用的网关模型，实例复用平台托管的用户 client key。' : '模型列表展示实例可直连的模型目录，实例自行持有 provider key。' }}
                  </div>
                  <div>
                    当前绑定：client key {{ instance?.llm_client_key_id ? `${instance.llm_client_key_id.slice(0, 8)}…` : '未绑定' }}，
                    最近同步 {{ instance?.llm_last_synced_at ? formatDate(instance.llm_last_synced_at) : '尚未同步' }}
                  </div>
                </div>
                <NAlert v-if="llmAccessMode === 'gateway'" type="info" size="small">
                  平台网关模式下，下面的模型清单只允许选择“模型发布配置”中已启用的发布模型。
                </NAlert>
                <NAlert v-else type="warning" size="small">
                  直连模式下，实例将直接持有 provider key。平台配额治理和统一审计能力会下降。
                </NAlert>
              </div>
            </NCard>

            <NCard title="当前模型配置" size="small">
              <template #header-extra>
                <NButton size="small" type="primary" @click="openAddModelModal">
                  + 添加模型
                </NButton>
              </template>

              <NSpin :show="modelsLoading">
                <div v-if="!instanceModels.length" class="py-6 text-center text-gray-400">
                  暂未配置模型，点击右上角添加
                </div>
                <div v-else class="space-y-2">
                  <div class="mb-2 text-xs text-gray-400">
                    模型顺序决定 fallback 优先级：默认模型为主模型，其余按从上到下的顺序作为备选。
                  </div>
                  <div
                    v-for="(im, idx) in instanceModels"
                    :key="im.id"
                    class="flex items-center justify-between rounded-lg border px-4 py-3"
                  >
                    <div class="flex items-center gap-3">
                      <div class="flex flex-col gap-0.5 mr-1">
                        <NButton
                          text
                          size="tiny"
                          :disabled="idx === 0 || modelsSaving"
                          @click="moveModel(idx, 'up')"
                          title="上移"
                        >
                          <span style="font-size: 12px; line-height: 1">&#9650;</span>
                        </NButton>
                        <NButton
                          text
                          size="tiny"
                          :disabled="idx === instanceModels.length - 1 || modelsSaving"
                          @click="moveModel(idx, 'down')"
                          title="下移"
                        >
                          <span style="font-size: 12px; line-height: 1">&#9660;</span>
                        </NButton>
                      </div>
                      <NTag v-if="im.is_default" type="primary" size="small">默认</NTag>
                      <NTag v-else size="small">备选 {{ idx }}</NTag>
                      <NTag v-if="im.has_api_key" type="success" size="small">自定义 Key</NTag>
                      <span class="font-medium">{{ im.model?.display_name }}</span>
                      <span class="text-xs text-gray-400">{{ im.model?.full_name }}</span>
                    </div>
                    <NSpace>
                      <NButton
                        v-if="!im.is_default"
                        size="small"
                        @click="setDefaultModel(im.model!.id)"
                        :loading="modelsSaving"
                      >
                        设为默认
                      </NButton>
                      <NButton
                        size="small"
                        type="error"
                        @click="removeModel(im.model!.id)"
                        :loading="modelsSaving"
                      >
                        移除
                      </NButton>
                    </NSpace>
                  </div>
                </div>
              </NSpin>
            </NCard>

            <NCard title="运行时设置" size="small" class="mt-3">
              <div class="space-y-3">
                <div class="flex items-center gap-3">
                  <span class="text-sm text-gray-600">浏览器工具</span>
                  <NSwitch
                    :value="browserEnabled"
                    :loading="browserSaving"
                    @update:value="toggleBrowser"
                  />
                  <span class="text-xs text-gray-400">
                    {{ browserEnabled ? 'Agent 可使用浏览器访问网页' : 'Agent 无法使用浏览器' }}
                  </span>
                </div>
                <div class="flex items-center gap-3">
                  <span class="text-sm text-gray-600">Kimi Web Search</span>
                  <NSwitch
                    :value="kimiWebSearchEnabled"
                    :loading="kimiWebSearchSaving"
                    @update:value="toggleKimiWebSearch"
                  />
                  <span class="text-xs text-gray-400">
                    {{ kimiWebSearchEnabled ? '部署时会为该实例写入 Kimi Web Search 配置' : '不会为该实例新增 Web Search 配置' }}
                  </span>
                </div>
              </div>
            </NCard>

            <NAlert type="info" class="mt-3" size="small">
              修改模型或运行时配置后，需重新部署实例才能生效。
            </NAlert>
          </NTabPane>

          <NTabPane v-if="canManageInstance && !localManualMode" name="channels" tab="渠道配置">
            <OpenClawChannelConfigPanel :instance-id="instanceId" @updated="handleConfigUpdated" />
          </NTabPane>

          <NTabPane v-if="canManageInstance && !localManualMode" name="openclaw-json" tab="openclaw.json">
            <OpenClawJsonEditor :instance-id="instanceId" @updated="handleConfigUpdated" />
          </NTabPane>

          <!-- File Manager Tab -->
          <NTabPane v-if="!localManualMode" name="files" tab="文件管理">
            <NCard title="soul-agent 文件管理">
              <OpenClawFileManager :instance-id="instanceId" />
            </NCard>
          </NTabPane>

          <!-- Logs Tab -->
          <NTabPane v-if="canManageInstance && !localManualMode" name="logs" tab="容器日志">
            <NCard title="容器日志">
              <template #header-extra>
                <NButton size="small" :loading="logsLoading" @click="handleLoadLogs">
                  刷新日志
                </NButton>
              </template>
              <NCode
                v-if="logs"
                :code="logs"
                language="log"
                style="max-height: 400px; overflow: auto; white-space: pre-wrap"
              />
              <div v-else class="text-gray-400">点击「刷新日志」加载容器输出</div>
            </NCard>
          </NTabPane>

          <!-- Deploy Logs Tab -->
          <NTabPane v-if="canManageInstance && !localManualMode" name="deploy-logs" tab="部署历史">
            <NCard title="部署历史">
              <template #header-extra>
                <NButton size="small" :loading="deployLogsLoading" @click="loadDeployLogs">
                  刷新
                </NButton>
              </template>
              <div v-if="deployLogsLoading && !deployLogs.length" class="py-4 text-center text-gray-400">
                加载中…
              </div>
              <div v-else-if="!deployLogs.length" class="py-4 text-gray-400">暂无部署记录</div>
              <div v-else class="space-y-3">
                <div
                  v-for="log in deployLogs"
                  :key="log.id"
                  class="rounded-lg border p-3"
                >
                  <div class="flex items-center gap-3">
                    <NTag
                      :type="log.status === 'running' ? 'info' : log.status === 'success' ? 'success' : 'error'"
                      size="small"
                    >
                      <span v-if="log.status === 'running'" class="mr-1 animate-spin inline-block">⟳</span>
                      {{ log.status === 'running' ? '进行中' : log.status === 'success' ? '成功' : '失败' }}
                    </NTag>
                    <NTag size="small">{{ log.action }}</NTag>
                    <span class="text-xs text-gray-500">{{ formatDate(log.started_at) }}</span>
                    <span v-if="log.finished_at" class="text-xs text-gray-400">
                      → {{ formatDate(log.finished_at) }}
                    </span>
                  </div>
                  <NCode
                    v-if="log.log_text"
                    :code="log.log_text"
                    language="log"
                    class="mt-2"
                    style="max-height: 200px; overflow: auto; white-space: pre-wrap; font-size: 0.75rem"
                  />
                </div>
              </div>
            </NCard>
          </NTabPane>
        </NTabs>
      </template>
    </NSpin>
  </div>

  <!-- Add Model Modal -->
  <NModal v-model:show="showAddModelModal" preset="card" title="从模型目录添加" style="width: 620px">
    <div class="space-y-4 max-h-96 overflow-y-auto pr-1">
      <NAlert v-if="llmAccessMode === 'gateway'" type="info" size="small">
        平台网关模式下，只展示“模型发布配置”中已启用的发布模型。
      </NAlert>
      <div v-for="group in addablePending" :key="group.provider.id">
        <div class="mb-1 text-sm font-semibold text-gray-600">{{ group.provider.display_name }}</div>
        <div
          v-for="m in group.models"
          :key="m.id"
          class="flex items-center gap-3 rounded px-3 py-2 hover:bg-gray-50 cursor-pointer"
          @click="pendingChecked.has(m.id) ? pendingChecked.delete(m.id) : pendingChecked.add(m.id)"
        >
          <NCheckbox
            :checked="pendingChecked.has(m.id)"
            @update:checked="(v: boolean) => v ? pendingChecked.add(m.id) : pendingChecked.delete(m.id)"
          />
          <div class="min-w-0 flex-1">
            <div class="text-sm">
              {{ llmAccessMode === 'gateway' ? (getGatewayRoute(m.id)?.published_name || m.display_name) : m.display_name }}
            </div>
            <div class="truncate text-xs text-gray-400">
              {{ llmAccessMode === 'gateway' ? `${m.display_name} · ${m.full_name}` : m.full_name }}
            </div>
          </div>
          <span class="text-xs text-gray-400">{{ m.model_id }}</span>
          <NTag v-if="m.reasoning" size="small" type="warning">推理</NTag>
        </div>
      </div>
      <div v-if="!addablePending.length" class="py-6 text-center text-gray-400">
        {{ llmAccessMode === 'gateway' ? '没有更多已发布且启用的模型可添加' : '所有可用模型均已添加' }}
      </div>
    </div>
    <NDivider v-if="pendingChecked.size > 0" />
    <div v-if="pendingChecked.size > 0" class="space-y-2">
      <div class="text-sm text-gray-600">设置默认模型（可选）：</div>
      <NRadioGroup v-model:value="pendingDefault">
        <div
          v-for="id in [...pendingChecked]"
          :key="id"
          class="mb-1"
        >
          <NRadio :value="id">
            {{ llmAccessMode === 'gateway' ? (getGatewayRoute(id)?.published_name || catalogModels.find((m) => m.id === id)?.display_name || id) : (catalogModels.find((m) => m.id === id)?.display_name || id) }}
          </NRadio>
        </div>
      </NRadioGroup>
    </div>
    <template #footer>
      <NSpace justify="end">
        <NButton @click="showAddModelModal = false">取消</NButton>
        <NButton type="primary" :loading="modelsSaving" @click="confirmAddModels">
          添加 {{ pendingChecked.size }} 个模型
        </NButton>
      </NSpace>
    </template>
  </NModal>
</template>
