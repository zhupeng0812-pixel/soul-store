<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NButton,
  NCollapse,
  NCollapseItem,
  NEmpty,
  NForm,
  NFormItem,
  NInput,
  NInputNumber,
  NModal,
  NSelect,
  NSwitch,
  NTag,
  useMessage,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import DesktopOverflowTooltip from '../components/DesktopOverflowTooltip.vue'
import {
  desktopThemeModeOptions,
  desktopThemePresetOptions,
  normalizeDesktopThemeMode,
  normalizeDesktopThemePreset,
  normalizeDesktopThemeSettings,
} from '../theme-presets'
import { desktopFeedbackCopy, resolveDesktopFeedbackMessage } from '../copy/feedback'
import type {
  DesktopAppPaths,
  DesktopModelApiType,
  DesktopModelConfig,
  DesktopModelProvider,
  DesktopSettings,
  DesktopUpdateCheck,
} from '../types'

type SettingsSectionId = 'account' | 'workspace' | 'runtime' | 'diagnostics' | 'about'

interface SettingsSectionItem {
  id: SettingsSectionId
  label: string
  eyebrow: string
  description: string
  summary: string
}

type DesktopThemeSettings = DesktopSettings & {
  themePreset?: string
}

const DINGTALK_DOCS_PHASE2A_CAPABILITIES = ['docs.read_meta', 'docs.create_folder', 'docs.overwrite']
const DINGTALK_DOCS_AUTH_POLL_MS = 1500

const router = useRouter()
const route = useRoute()
const message = useMessage()
const desktopCommands = useDesktopCommands()
const showServerUrlDetails = import.meta.env.DEV
const loading = ref(false)
const exporting = ref(false)
const checkingUpdates = ref(false)
const loggingOutCloud = ref(false)
const savingTheme = ref(false)
const savingModels = ref(false)
const savingProvider = ref(false)
const savingModel = ref(false)
const testingProviderId = ref<string | null>(null)
const testingModelId = ref<string | null>(null)
const settings = ref<DesktopThemeSettings | null>(null)
const updateInfo = ref<DesktopUpdateCheck | null>(null)
const localPaths = ref<DesktopAppPaths | null>(null)
const cloudSession = ref<Awaited<ReturnType<typeof desktopApi.cloud.getSession>> | null>(null)
const dingtalkDocsAuthorizationStatus = ref<Awaited<ReturnType<typeof desktopApi.cloud.getDingtalkDocsAuthorizationStatus>> | null>(null)
const dingtalkDocsAuthorizationRequest = ref<Awaited<ReturnType<typeof desktopApi.cloud.getDingtalkDocsAuthorizationRequest>> | null>(null)
const dingtalkDocsAuthorizationLoading = ref(false)
const draftApiKeys = ref<Record<string, string>>({})
const providerApiKeyDraft = ref('')
const expandedProviders = ref<string[]>([])
let disposeUpdateListener: (() => void) | null = null
let dingtalkDocsAuthorizationPollTimer: number | null = null
let dingtalkDocsAuthorizationFlowToken = 0

const providerModalVisible = ref(false)
const providerModalTitle = ref('新增 Provider')
const editingProviderId = ref<string | null>(null)
const providerForm = reactive<DesktopModelProvider>({
  providerId: '',
  name: '',
  displayName: '',
  apiType: 'openai_compatible',
  baseUrl: '',
  apiKeyRef: '',
  enabled: true,
  config: {},
})

const modelModalVisible = ref(false)
const modelModalTitle = ref('新增模型')
const editingModelId = ref<string | null>(null)
const modelForm = reactive<DesktopModelConfig>({
  modelId: '',
  providerId: '',
  name: '',
  displayName: '',
  description: '',
  supportsTools: true,
  temperature: 0.2,
  maxTokens: null,
  enabled: true,
  sortOrder: 100,
  config: {},
})

const providers = computed(() => settings.value?.modelProviders || [])
const models = computed(() => settings.value?.models || [])
const canInstallUpdate = computed(() => Boolean(updateInfo.value?.canInstall))
const latestVersionLabel = computed(() => updateInfo.value?.latestVersion || '未检查')
const installUpdateActionLabel = computed(() =>
  desktopApi.bridge().env.platform === 'darwin' ? '打开安装包' : '安装更新',
)
const updateProgressLabel = computed(() => {
  if (updateInfo.value?.status !== 'downloading') {
    return null
  }
  if (typeof updateInfo.value.downloadPercent === 'number') {
    return `${updateInfo.value.downloadPercent.toFixed(updateInfo.value.downloadPercent >= 10 ? 0 : 1)}%`
  }
  return '下载中'
})
const modelsByProvider = computed(() => {
  const grouped = new Map<string, DesktopModelConfig[]>()
  for (const provider of providers.value) {
    grouped.set(provider.providerId, [])
  }
  for (const model of models.value) {
    const current = grouped.get(model.providerId)
    if (current) {
      current.push(model)
    } else {
      grouped.set(model.providerId, [model])
    }
  }
  for (const current of grouped.values()) {
    current.sort((a, b) => {
      if (a.sortOrder !== b.sortOrder) return a.sortOrder - b.sortOrder
      return a.displayName.localeCompare(b.displayName)
    })
  }
  return grouped
})

const providerApiTypeOptions = [
  { label: 'OpenAI 兼容', value: 'openai_compatible' },
  { label: 'Ollama', value: 'ollama' },
]

const themeModeOptions = desktopThemeModeOptions
const themePresetOptions = desktopThemePresetOptions

const activeSettingsSection = ref<SettingsSectionId>('account')
const activeThemePreset = computed(() => normalizeDesktopThemePreset(settings.value?.themePreset))
const activeThemePresetMeta = computed(
  () => themePresetOptions.find((item) => item.value === activeThemePreset.value) || themePresetOptions[0]!,
)
const themeModeLabel = computed(
  () => themeModeOptions.find((item) => item.value === normalizeDesktopThemeMode(settings.value?.theme))?.label || '跟随系统',
)
const themeLabel = computed(() => `${activeThemePresetMeta.value.label} · ${themeModeLabel.value}`)
const dingtalkDocsAuthorizationStatusTag = computed(() => {
  switch (dingtalkDocsAuthorizationStatus.value?.status || 'missing') {
    case 'granted':
      return '已授权'
    case 'pending':
      return '待确认'
    case 'expired':
      return '已过期'
    case 'revoked':
      return '已撤销'
    default:
      return '未授权'
  }
})
const dingtalkDocsAuthorizationTagType = computed(() => {
  switch (dingtalkDocsAuthorizationStatus.value?.status || 'missing') {
    case 'granted':
      return 'success'
    case 'pending':
      return 'warning'
    case 'expired':
    case 'revoked':
      return 'error'
    default:
      return 'default'
  }
})
const dingtalkDocsAuthorizationDetail = computed(() => {
  switch (dingtalkDocsAuthorizationStatus.value?.status || 'missing') {
    case 'granted':
      return 'phase 2A 的钉钉文档委托权限已就绪，后续 docs 读写会复用这次授权。'
    case 'pending':
      return '浏览器授权已发起，完成钉钉确认后桌面端会自动刷新状态。'
    case 'expired':
      return '上一次钉钉文档授权已过期，需要重新打开浏览器完成授权。'
    case 'revoked':
      return '该授权已被撤销，需要重新发起钉钉文档授权。'
    default:
      return '为 dingtalk-docs 申请 phase 2A 所需的委托权限：读取元信息、创建文件夹、覆写文档。'
  }
})

const settingsSections = computed<SettingsSectionItem[]>(() => [
  {
    id: 'account',
    label: '账号与云端',
    eyebrow: 'Cloud',
    description: '账号、组织与云端状态。',
    summary: cloudSession.value?.loggedIn ? '已连接' : '未登录',
  },
  {
    id: 'workspace',
    label: '本地工作区',
    eyebrow: 'Workspace',
    description: '主题和工作区行为。',
    summary: themeLabel.value,
  },
  {
    id: 'runtime',
    label: '模型',
    eyebrow: 'Model',
    description: 'Provider、模型和 API Key。',
    summary: providers.value.length ? `${providers.value.length} 个 Provider` : '未配置',
  },
  {
    id: 'diagnostics',
    label: '诊断与更新',
    eyebrow: 'Ops',
    description: '更新、诊断和状态文件。',
    summary: checkingUpdates.value ? '检查中' : updateInfo.value?.detail || '待检查',
  },
  {
    id: 'about',
    label: '关于',
    eyebrow: 'About',
    description: '版本、目录和环境信息。',
    summary: updateInfo.value?.currentVersion || '0.1.6',
  },
])

const activeSettingsSectionMeta = computed<SettingsSectionItem>(
  () => settingsSections.value.find((item) => item.id === activeSettingsSection.value) || settingsSections.value[0]!,
)
const settingsFeedback = desktopFeedbackCopy.settings

function normalizeSettingsSection(value: unknown): SettingsSectionId {
  const normalized = String(Array.isArray(value) ? value[0] || '' : value || '').trim()
  if (
    normalized === 'account' ||
    normalized === 'workspace' ||
    normalized === 'runtime' ||
    normalized === 'diagnostics' ||
    normalized === 'about'
  ) {
    return normalized
  }
  if (normalized === 'environment') {
    return 'runtime'
  }
  return 'account'
}

function syncRouteQueryToState() {
  const nextSection = normalizeSettingsSection(route.query.section)
  activeSettingsSection.value = nextSection
}

function normalizeThemeSettingsValue(
  value: DesktopSettings | DesktopThemeSettings | null | undefined,
): DesktopThemeSettings | null {
  return normalizeDesktopThemeSettings(value as DesktopThemeSettings | null)
}

function cloneThemeSettings(value: DesktopThemeSettings): DesktopThemeSettings {
  return JSON.parse(JSON.stringify(value)) as DesktopThemeSettings
}

function createProviderDraft(): DesktopModelProvider {
  return {
    providerId: crypto.randomUUID(),
    name: '',
    displayName: '',
    apiType: 'openai_compatible',
    baseUrl: '',
    apiKeyRef: `provider-secret-${Date.now()}`,
    enabled: true,
    config: {},
  }
}

function createModelDraft(providerId = ''): DesktopModelConfig {
  return {
    modelId: crypto.randomUUID(),
    providerId,
    name: '',
    displayName: '',
    description: '',
    supportsTools: true,
    temperature: 0.2,
    maxTokens: null,
    enabled: true,
    sortOrder: 100,
    config: {},
  }
}

function clearDingtalkDocsAuthorizationPollTimer() {
  if (dingtalkDocsAuthorizationPollTimer !== null) {
    window.clearTimeout(dingtalkDocsAuthorizationPollTimer)
    dingtalkDocsAuthorizationPollTimer = null
  }
}

function resetDingtalkDocsAuthorizationState(clearRequest = false) {
  dingtalkDocsAuthorizationFlowToken += 1
  clearDingtalkDocsAuthorizationPollTimer()
  dingtalkDocsAuthorizationStatus.value = null
  if (clearRequest) {
    dingtalkDocsAuthorizationRequest.value = null
  }
}

async function loadDingtalkDocsAuthorizationRequest(authRequestId: string) {
  if (!authRequestId || !cloudSession.value?.loggedIn) return null
  const request = await desktopApi.cloud.getDingtalkDocsAuthorizationRequest(authRequestId)
  dingtalkDocsAuthorizationRequest.value = request
  return request
}

function scheduleDingtalkDocsAuthorizationPoll(flowToken: number, delayMs = DINGTALK_DOCS_AUTH_POLL_MS) {
  clearDingtalkDocsAuthorizationPollTimer()
  dingtalkDocsAuthorizationPollTimer = window.setTimeout(() => {
    void pollDingtalkDocsAuthorization(flowToken)
  }, delayMs)
}

async function pollDingtalkDocsAuthorization(flowToken: number) {
  if (flowToken !== dingtalkDocsAuthorizationFlowToken || !cloudSession.value?.loggedIn) return
  try {
    const status = await desktopApi.cloud.getDingtalkDocsAuthorizationStatus({
      capabilitySet: DINGTALK_DOCS_PHASE2A_CAPABILITIES,
    })
    if (flowToken !== dingtalkDocsAuthorizationFlowToken) return
    dingtalkDocsAuthorizationStatus.value = status
    if (status.authRequestId) {
      await loadDingtalkDocsAuthorizationRequest(status.authRequestId)
    }
    if (status.status === 'pending' && status.authRequestId) {
      scheduleDingtalkDocsAuthorizationPoll(flowToken)
      return
    }
    clearDingtalkDocsAuthorizationPollTimer()
  } catch (error) {
    if (flowToken !== dingtalkDocsAuthorizationFlowToken) return
    console.warn('[desktop-dingtalk-docs-auth] poll failed', error)
    scheduleDingtalkDocsAuthorizationPoll(flowToken, DINGTALK_DOCS_AUTH_POLL_MS * 2)
  }
}

async function loadDingtalkDocsAuthorizationStatus(options: { announceErrors?: boolean } = {}) {
  if (!cloudSession.value?.loggedIn) {
    resetDingtalkDocsAuthorizationState(true)
    return null
  }
  dingtalkDocsAuthorizationLoading.value = true
  try {
    const status = await desktopApi.cloud.getDingtalkDocsAuthorizationStatus({
      capabilitySet: DINGTALK_DOCS_PHASE2A_CAPABILITIES,
    })
    dingtalkDocsAuthorizationStatus.value = status
    if (status.authRequestId) {
      await loadDingtalkDocsAuthorizationRequest(status.authRequestId)
    } else {
      dingtalkDocsAuthorizationRequest.value = null
    }
    if (status.status === 'pending' && status.authRequestId) {
      scheduleDingtalkDocsAuthorizationPoll(dingtalkDocsAuthorizationFlowToken)
    } else {
      clearDingtalkDocsAuthorizationPollTimer()
    }
    return status
  } catch (error) {
    if (options.announceErrors) {
      message.error(error instanceof Error ? error.message : '读取钉钉文档授权状态失败')
    }
    return null
  } finally {
    dingtalkDocsAuthorizationLoading.value = false
  }
}

async function startDingtalkDocsAuthorization() {
  if (!cloudSession.value?.loggedIn) {
    message.warning('请先登录云端账号')
    return
  }
  dingtalkDocsAuthorizationLoading.value = true
  clearDingtalkDocsAuthorizationPollTimer()
  const flowToken = ++dingtalkDocsAuthorizationFlowToken
  try {
    const request = await desktopApi.cloud.startDingtalkDocsAuthorization({
      capabilitySet: DINGTALK_DOCS_PHASE2A_CAPABILITIES,
    })
    if (flowToken !== dingtalkDocsAuthorizationFlowToken) return
    dingtalkDocsAuthorizationRequest.value = request
    dingtalkDocsAuthorizationStatus.value = {
      capabilitySet: request.capabilitySet,
      status: request.status,
      authRequestId: request.authRequestId,
      authorizationId: request.authorizationId || null,
      expiresAt: request.expiresAt,
      grantedAt: null,
      updatedAt: request.requestedAt,
    }
    await desktopApi.app.openExternal(request.authUrl)
    message.info('已在系统默认浏览器打开钉钉文档授权页')
    scheduleDingtalkDocsAuthorizationPoll(flowToken, 300)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '发起钉钉文档授权失败')
  } finally {
    dingtalkDocsAuthorizationLoading.value = false
  }
}

async function reopenDingtalkDocsAuthorization() {
  const request = dingtalkDocsAuthorizationRequest.value
  if (!request?.authUrl) {
    await startDingtalkDocsAuthorization()
    return
  }
  try {
    await desktopApi.app.openExternal(request.authUrl)
    scheduleDingtalkDocsAuthorizationPoll(dingtalkDocsAuthorizationFlowToken, 300)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '打开钉钉文档授权页失败')
  }
}

async function load() {
  loading.value = true
  try {
    const [nextSettings, nextUpdateInfo, nextLocalPaths, nextCloudSession] = await Promise.all([
      desktopApi.settings.get(),
      desktopApi.app.getUpdateState(),
      desktopApi.app.getPaths(),
      desktopApi.cloud.getSession(),
    ])
    settings.value = normalizeThemeSettingsValue(nextSettings)
    updateInfo.value = nextUpdateInfo
    localPaths.value = nextLocalPaths
    cloudSession.value = nextCloudSession
    const nextKeys: Record<string, string> = {}
    for (const provider of nextSettings.modelProviders) {
      nextKeys[provider.providerId] =
        (provider.apiKeyRef && (await desktopApi.settings.getSecret(provider.apiKeyRef))) || ''
    }
    draftApiKeys.value = nextKeys
    expandedProviders.value = nextSettings.modelProviders.map((provider) => provider.providerId)
    await loadDingtalkDocsAuthorizationStatus()
  } finally {
    loading.value = false
  }
}

async function saveGeneralSettings() {
  if (!settings.value) return
  loading.value = true
  try {
    const nextSettings = await desktopApi.settings.set({
      onboardingCompleted: settings.value.onboardingCompleted,
      theme: normalizeDesktopThemeMode(settings.value.theme),
      themePreset: normalizeDesktopThemePreset(settings.value.themePreset),
      account: settings.value.account,
      workspace: settings.value.workspace,
    } as Partial<DesktopSettings>)
    settings.value = normalizeThemeSettingsValue(nextSettings)
    message.success(settingsFeedback.settingsSaved)
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, settingsFeedback.settingsSaveFailed))
  } finally {
    loading.value = false
  }
}

function emitSettingsPreview(nextSettings: DesktopThemeSettings) {
  window.dispatchEvent(new CustomEvent('desktop:settings-updated', { detail: nextSettings }))
}

async function persistThemePreview(patch: { theme?: string; themePreset?: string }) {
  if (!settings.value) return
  const previousSettings = cloneThemeSettings(settings.value)
  const nextSettings = normalizeThemeSettingsValue({
    ...settings.value,
    ...patch,
  })
  if (!nextSettings) return
  settings.value = nextSettings
  emitSettingsPreview(nextSettings)
  savingTheme.value = true
  try {
    const storedSettings = await desktopApi.settings.set(patch as Partial<DesktopSettings>)
    settings.value = normalizeThemeSettingsValue(storedSettings)
  } catch (error) {
    settings.value = previousSettings
    emitSettingsPreview(previousSettings)
    message.error(resolveDesktopFeedbackMessage(error, settingsFeedback.themeSwitchFailed))
  } finally {
    savingTheme.value = false
  }
}

async function handleThemeChange(theme: string) {
  await persistThemePreview({ theme: normalizeDesktopThemeMode(theme) })
}

async function handleThemePresetChange(themePreset: string) {
  const normalizedThemePreset = normalizeDesktopThemePreset(themePreset)
  if (normalizedThemePreset === activeThemePreset.value) return
  await persistThemePreview({ themePreset: normalizedThemePreset })
}

async function persistModelCatalog(successMessage: string = settingsFeedback.modelCatalogSaved) {
  if (!settings.value) return
  savingModels.value = true
  try {
    const nextSettings = await desktopApi.settings.set({
      modelProviders: settings.value.modelProviders,
      models: settings.value.models,
    })
    await Promise.all(
      nextSettings.modelProviders.map((provider) =>
        desktopApi.settings.setSecret(
          provider.apiKeyRef,
          draftApiKeys.value[provider.providerId]?.trim() || null,
        ),
      ),
    )
    settings.value = normalizeThemeSettingsValue(nextSettings)
    message.success(successMessage)
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, settingsFeedback.modelCatalogSaveFailed))
    throw error
  } finally {
    savingModels.value = false
  }
}

async function saveModelCatalog() {
  await persistModelCatalog(settingsFeedback.modelCatalogSaved)
}

async function exportDiagnostics() {
  exporting.value = true
  try {
    const target = await desktopApi.app.exportDiagnostics()
    message.success(settingsFeedback.diagnosticsExported(target))
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, settingsFeedback.diagnosticsExportFailed))
  } finally {
    exporting.value = false
  }
}

async function checkUpdates() {
  checkingUpdates.value = true
  try {
    updateInfo.value = await desktopApi.app.checkForUpdates()
  } finally {
    checkingUpdates.value = false
  }
}

async function installUpdate() {
  try {
    await desktopApi.app.installUpdate()
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, '启动更新安装失败'))
  }
}

async function openDesktopHome() {
  if (!localPaths.value) return
  await desktopApi.app.openPath(localPaths.value.desktopHome)
}

async function revealStateFile() {
  if (!localPaths.value) return
  await desktopApi.app.revealPath(localPaths.value.stateFile)
}

async function logoutCloud() {
  loggingOutCloud.value = true
  try {
    await desktopApi.cloud.logout()
    cloudSession.value = await desktopApi.cloud.getSession()
    resetDingtalkDocsAuthorizationState(true)
    message.success(settingsFeedback.cloudLoggedOut)
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, settingsFeedback.cloudLogoutFailed))
  } finally {
    loggingOutCloud.value = false
  }
}

function resetProviderForm(nextValue = createProviderDraft()) {
  providerForm.providerId = nextValue.providerId
  providerForm.name = nextValue.name
  providerForm.displayName = nextValue.displayName
  providerForm.apiType = nextValue.apiType as DesktopModelApiType
  providerForm.baseUrl = nextValue.baseUrl
  providerForm.apiKeyRef = nextValue.apiKeyRef
  providerForm.enabled = nextValue.enabled
  providerForm.config = { ...(nextValue.config || {}) }
  providerApiKeyDraft.value = draftApiKeys.value[nextValue.providerId] || ''
}

function openCreateProvider() {
  editingProviderId.value = null
  providerModalTitle.value = '新增 Provider'
  resetProviderForm()
  providerModalVisible.value = true
}

function openEditProvider(provider: DesktopModelProvider) {
  editingProviderId.value = provider.providerId
  providerModalTitle.value = '编辑 Provider'
  resetProviderForm(provider)
  providerModalVisible.value = true
}

async function submitProvider() {
  if (!settings.value) return
  if (!providerForm.name.trim() || !providerForm.displayName.trim() || !providerForm.baseUrl.trim()) {
    message.warning(settingsFeedback.providerRequired)
    return
  }
  savingProvider.value = true
  const nextProvider: DesktopModelProvider = {
    providerId: providerForm.providerId || crypto.randomUUID(),
    name: providerForm.name.trim(),
    displayName: providerForm.displayName.trim(),
    apiType: providerForm.apiType,
    baseUrl: providerForm.baseUrl.trim(),
    apiKeyRef: providerForm.apiKeyRef || `provider-secret-${Date.now()}`,
    enabled: providerForm.enabled,
    config: { ...(providerForm.config || {}) },
  }
  if (editingProviderId.value) {
    settings.value.modelProviders = settings.value.modelProviders.map((provider) =>
      provider.providerId === editingProviderId.value ? nextProvider : provider,
    )
  } else {
    settings.value.modelProviders = [...settings.value.modelProviders, nextProvider]
  }
  draftApiKeys.value[nextProvider.providerId] ||= ''
  draftApiKeys.value[nextProvider.providerId] = providerApiKeyDraft.value
  if (!expandedProviders.value.includes(nextProvider.providerId)) {
    expandedProviders.value = [...expandedProviders.value, nextProvider.providerId]
  }
  try {
    await persistModelCatalog(
      editingProviderId.value ? settingsFeedback.providerUpdated : settingsFeedback.providerSaved,
    )
    providerModalVisible.value = false
  } finally {
    savingProvider.value = false
  }
}

function removeProvider(provider: DesktopModelProvider) {
  if (!settings.value) return
  settings.value.modelProviders = settings.value.modelProviders.filter(
    (item) => item.providerId !== provider.providerId,
  )
  settings.value.models = settings.value.models.filter((item) => item.providerId !== provider.providerId)
  delete draftApiKeys.value[provider.providerId]
}

function resetModelForm(nextValue = createModelDraft()) {
  modelForm.modelId = nextValue.modelId
  modelForm.providerId = nextValue.providerId
  modelForm.name = nextValue.name
  modelForm.displayName = nextValue.displayName
  modelForm.description = nextValue.description
  modelForm.supportsTools = nextValue.supportsTools
  modelForm.temperature = nextValue.temperature ?? 0.2
  modelForm.maxTokens = nextValue.maxTokens ?? null
  modelForm.enabled = nextValue.enabled
  modelForm.sortOrder = nextValue.sortOrder
  modelForm.config = { ...(nextValue.config || {}) }
}

function openCreateModel(providerId: string) {
  editingModelId.value = null
  modelModalTitle.value = '新增模型'
  resetModelForm(createModelDraft(providerId))
  modelModalVisible.value = true
}

function openEditModel(model: DesktopModelConfig) {
  editingModelId.value = model.modelId
  modelModalTitle.value = '编辑模型'
  resetModelForm(model)
  modelModalVisible.value = true
}

async function submitModel() {
  if (!settings.value) return
  if (!modelForm.providerId || !modelForm.name.trim() || !modelForm.displayName.trim()) {
    message.warning(settingsFeedback.modelRequired)
    return
  }
  savingModel.value = true
  const nextModel: DesktopModelConfig = {
    modelId: modelForm.modelId || crypto.randomUUID(),
    providerId: modelForm.providerId,
    name: modelForm.name.trim(),
    displayName: modelForm.displayName.trim(),
    description: modelForm.description.trim(),
    supportsTools: modelForm.supportsTools,
    temperature: modelForm.temperature ?? 0.2,
    maxTokens: modelForm.maxTokens ?? null,
    enabled: modelForm.enabled,
    sortOrder: modelForm.sortOrder || 100,
    config: { ...(modelForm.config || {}) },
  }
  if (editingModelId.value) {
    settings.value.models = settings.value.models.map((model) =>
      model.modelId === editingModelId.value ? nextModel : model,
    )
  } else {
    settings.value.models = [...settings.value.models, nextModel]
  }
  try {
    await persistModelCatalog(
      editingModelId.value ? settingsFeedback.modelUpdated : settingsFeedback.modelSaved,
    )
    modelModalVisible.value = false
  } finally {
    savingModel.value = false
  }
}

function removeModel(modelId: string) {
  if (!settings.value) return
  settings.value.models = settings.value.models.filter((item) => item.modelId !== modelId)
}

async function testProvider(provider: DesktopModelProvider) {
  const providerModels = modelsByProvider.value.get(provider.providerId) || []
  if (!providerModels.length) {
    message.warning(settingsFeedback.modelNeedProvider)
    return
  }
  testingProviderId.value = provider.providerId
  try {
    const result = await desktopApi.runtime.testProvider(provider.providerId)
    if (result.ok) {
      message.success(settingsFeedback.providerConnected(provider.displayName))
    } else {
      message.error(resolveDesktopFeedbackMessage(result.detail, settingsFeedback.providerConnectFailed))
    }
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, settingsFeedback.providerConnectFailed))
  } finally {
    testingProviderId.value = null
  }
}

async function testModel(model: DesktopModelConfig) {
  testingModelId.value = model.modelId
  try {
    const result = await desktopApi.runtime.testModel(model.modelId)
    if (result.ok) {
      message.success(settingsFeedback.modelConnected(model.displayName))
    } else {
      message.error(resolveDesktopFeedbackMessage(result.detail, settingsFeedback.modelConnectFailed))
    }
  } catch (error) {
    message.error(resolveDesktopFeedbackMessage(error, settingsFeedback.modelConnectFailed))
  } finally {
    testingModelId.value = null
  }
}

watch(
  () => [route.query.section, route.query.instanceId],
  () => {
    syncRouteQueryToState()
  },
)

onMounted(() => {
  syncRouteQueryToState()
  disposeUpdateListener = desktopApi.app.onUpdate((nextUpdateInfo) => {
    updateInfo.value = nextUpdateInfo
  })
  load().catch(() => {})
})

onBeforeUnmount(() => {
  clearDingtalkDocsAuthorizationPollTimer()
  disposeUpdateListener?.()
  disposeUpdateListener = null
})
</script>

<template>
  <div v-if="settings" class="desktop-page h-full overflow-hidden">
    <div class="grid min-h-0 flex-1 gap-3 xl:grid-cols-[240px_minmax(0,1fr)]">
      <aside class="desktop-panel-strong settings-nav flex min-h-0 flex-col p-3">
        <div class="mb-3">
          <div class="desktop-kicker">Settings Workbench</div>
          <div class="text-[18px] font-semibold tracking-[-0.03em] text-[var(--desktop-text)]">
            设置工作台
          </div>
          <div class="desktop-section-copy mt-1.5">
            统一管理账号、工作区和诊断。
          </div>
        </div>

        <div class="grid gap-2">
          <button
            v-for="section in settingsSections"
            :key="section.id"
            type="button"
            class="settings-nav-item text-left"
            :class="activeSettingsSection === section.id ? 'settings-nav-item-active' : 'settings-nav-item-idle'"
            @click="activeSettingsSection = section.id"
          >
            <div class="settings-nav-item-head">
              <div class="min-w-0">
                <div class="settings-nav-eyebrow">{{ section.eyebrow }}</div>
                <DesktopOverflowTooltip
                  class="mt-1 truncate text-sm font-semibold text-[var(--desktop-text)]"
                  :content="section.label"
                >
                  {{ section.label }}
                </DesktopOverflowTooltip>
              </div>
              <DesktopOverflowTooltip class="settings-nav-summary" :content="section.summary">
                {{ section.summary }}
              </DesktopOverflowTooltip>
            </div>
            <div class="mt-2 text-xs leading-6 text-[var(--desktop-muted)]">
              {{ section.description }}
            </div>
          </button>
        </div>

      </aside>

      <div class="settings-detail min-h-0 flex flex-col gap-3">
        <section class="desktop-panel-strong shrink-0 p-4">
          <div class="settings-detail-header">
            <div class="min-w-0">
              <div class="desktop-kicker">{{ activeSettingsSectionMeta.eyebrow }}</div>
              <div class="mt-1.5 text-[18px] font-semibold tracking-[-0.03em] text-[var(--desktop-text)]">
                {{ activeSettingsSectionMeta.label }}
              </div>
              <div class="desktop-section-copy mt-1.5">
                {{ activeSettingsSectionMeta.description }}
              </div>
            </div>
            <div class="desktop-chip settings-detail-summary">
              {{ activeSettingsSectionMeta.summary }}
            </div>
          </div>
        </section>

        <div class="desktop-scrollbar min-h-0 flex-1 overflow-auto pr-1">
          <div class="flex min-h-full flex-col gap-3">
            <div
              v-if="activeSettingsSection === 'workspace' || activeSettingsSection === 'runtime'"
              class="flex min-h-0 flex-col gap-3"
            >
              <div v-if="activeSettingsSection === 'workspace'" class="grid items-stretch gap-3 lg:grid-cols-2">
          <section class="desktop-panel-strong flex h-full flex-col p-4">
            <div class="mb-3">
              <div class="desktop-section-title">外观</div>
              <div class="desktop-section-copy mt-0.5">主题和预设会立即生效。</div>
            </div>
            <div class="settings-theme-grid">
              <button
                v-for="preset in themePresetOptions"
                :key="preset.value"
                type="button"
                class="settings-theme-card text-left"
                :class="preset.value === activeThemePreset ? 'settings-theme-card-active' : 'settings-theme-card-idle'"
                @click="handleThemePresetChange(preset.value)"
              >
                <div class="settings-theme-card-head">
                  <div class="min-w-0">
                    <div class="settings-theme-card-eyebrow">{{ preset.eyebrow }}</div>
                    <div class="settings-theme-card-title">{{ preset.label }}</div>
                  </div>
                  <span class="settings-theme-card-status">{{ preset.value === activeThemePreset ? '当前' : '预设' }}</span>
                </div>
                <div v-if="preset.logoSrc" class="settings-theme-card-logo-wrap">
                  <img :src="preset.logoSrc" :alt="preset.label" class="settings-theme-card-logo" />
                </div>
                <div class="settings-theme-card-copy">{{ preset.description }}</div>
                <div class="settings-theme-card-swatches" aria-hidden="true">
                  <span v-for="swatch in preset.swatches" :key="swatch" :style="{ background: swatch }" />
                </div>
              </button>
            </div>
            <NForm label-placement="top" class="mt-3 flex flex-1 flex-col">
              <div class="grid gap-x-3 sm:grid-cols-2">
                <NFormItem label="显示模式">
                  <NSelect
                    v-model:value="settings.theme"
                    :options="themeModeOptions"
                    :loading="savingTheme"
                    @update:value="handleThemeChange"
                  />
                </NFormItem>
                <NFormItem label="完成 onboarding">
                  <NSwitch v-model:value="settings.onboardingCompleted" />
                </NFormItem>
              </div>
              <div class="settings-theme-meta desktop-panel-muted mt-1 px-3 py-2.5 text-sm leading-7 text-[var(--desktop-muted)]">
                <div class="settings-theme-meta-row">
                  <div>
                    <div class="text-sm font-semibold text-[var(--desktop-text)]">{{ activeThemePresetMeta.label }}</div>
                    <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">
                      {{ activeThemePresetMeta.description }}
                    </div>
                  </div>
                  <div class="settings-theme-meta-badge">{{ themeModeLabel }}</div>
                </div>
              </div>
              <div class="mt-auto flex flex-wrap gap-2 pt-3">
                <NButton type="primary" strong :loading="loading" @click="saveGeneralSettings">保存外观</NButton>
              </div>
            </NForm>
          </section>

          <section class="desktop-panel-strong flex h-full flex-col p-4">
            <div class="mb-3">
              <div class="desktop-section-title">工作区面板</div>
              <div class="desktop-section-copy mt-0.5">控制启动恢复和关闭提醒。</div>
            </div>
            <NForm label-placement="top" class="flex flex-1 flex-col">
              <div class="grid gap-x-3 sm:grid-cols-2">
                <NFormItem label="启动时恢复上次工作区">
                  <NSwitch v-model:value="settings.workspace.reopenLastWorkspaceOnLaunch" />
                </NFormItem>
                <NFormItem label="恢复上次打开的文件页签">
                  <NSwitch v-model:value="settings.workspace.restoreTabsOnLaunch" />
                </NFormItem>
                <NFormItem label="关闭未保存文件前提醒" class="sm:col-span-2">
                  <NSwitch v-model:value="settings.workspace.confirmBeforeDiscardingChanges" />
                </NFormItem>
              </div>
              <div class="desktop-panel-muted mt-auto px-3 py-2.5 text-sm leading-7 text-[var(--desktop-muted)]">
                默认工作区类型已移到“工作区”页头部。
              </div>
              <div class="mt-3 flex gap-2">
                <NButton type="primary" strong :loading="loading" @click="saveGeneralSettings">保存工作区设置</NButton>
              </div>
            </NForm>
          </section>
        </div>

        <section
          v-if="activeSettingsSection === 'runtime'"
          class="desktop-panel-strong flex min-h-0 flex-1 flex-col p-4"
        >
          <div class="mb-3 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div class="desktop-section-title">本地模型目录</div>
              <div class="desktop-section-copy mt-0.5">按 Provider 管理模型目录。</div>
            </div>
            <div class="flex flex-wrap gap-2">
              <NButton size="small" tertiary @click="openCreateProvider">新增 Provider</NButton>
              <NButton size="small" type="primary" strong :loading="savingModels" @click="saveModelCatalog">保存目录</NButton>
            </div>
          </div>

          <div class="min-h-0 flex-1 overflow-auto pr-1">
            <NEmpty
              v-if="providers.length === 0"
              :description="settingsFeedback.providersEmpty"
            />
            <NCollapse v-else v-model:expanded-names="expandedProviders">
              <NCollapseItem
                v-for="provider in providers"
                :key="provider.providerId"
                :name="provider.providerId"
              >
                <template #header>
                  <div class="flex min-w-0 flex-wrap items-center gap-2">
                    <DesktopOverflowTooltip class="truncate font-medium" :content="provider.displayName">
                      {{ provider.displayName }}
                    </DesktopOverflowTooltip>
                    <NTag size="small" :bordered="false">{{ provider.name }}</NTag>
                    <NTag size="small" type="info" :bordered="false">{{ provider.apiType }}</NTag>
                    <NTag v-if="!provider.enabled" size="small" type="warning" :bordered="false">已停用</NTag>
                    <span class="text-xs text-stone-400">
                      {{ modelsByProvider.get(provider.providerId)?.length || 0 }} 个模型
                    </span>
                  </div>
                </template>
                <div class="space-y-2.5">
                  <div class="desktop-panel-muted p-3 text-sm text-[var(--desktop-muted)]">
                    <div class="flex flex-wrap items-center justify-between gap-3">
                      <div class="min-w-0">
                        <div class="font-medium text-stone-800">{{ provider.baseUrl }}</div>
                        <div class="mt-0.5 text-xs text-stone-500">API Key 保存在本地安全存储。</div>
                      </div>
                      <div class="flex flex-wrap gap-2">
                        <NButton
                          size="small"
                          tertiary
                          :loading="testingProviderId === provider.providerId"
                          @click="testProvider(provider)"
                        >
                          测试
                        </NButton>
                        <NButton size="small" tertiary @click="openEditProvider(provider)">编辑</NButton>
                        <NButton size="small" type="primary" @click="openCreateModel(provider.providerId)">新增模型</NButton>
                        <NButton size="small" tertiary @click="removeProvider(provider)">删除</NButton>
                      </div>
                    </div>
                    <div class="mt-2.5 grid gap-3 md:grid-cols-[minmax(0,1fr)_260px]">
                      <div class="grid gap-1 text-xs text-stone-500">
                        <div>API 类型：{{ provider.apiType }}</div>
                        <div>启用状态：{{ provider.enabled ? '启用' : '停用' }}</div>
                      </div>
                      <div>
                        <div class="mb-1.5 text-xs font-medium uppercase tracking-[0.18em] text-stone-400">API Key</div>
                        <NInput
                          v-model:value="draftApiKeys[provider.providerId]"
                          type="password"
                          show-password-on="click"
                          placeholder="本地免密服务可留空"
                        />
                      </div>
                    </div>
                  </div>

                  <div class="grid gap-1.5">
                    <div
                      v-for="model in modelsByProvider.get(provider.providerId) || []"
                      :key="model.modelId"
                      class="desktop-panel-muted px-3 py-2.5"
                    >
                      <div class="flex flex-wrap items-start justify-between gap-3">
                        <div class="min-w-0">
                          <div class="flex flex-wrap items-center gap-2">
                            <div class="text-sm font-medium text-stone-800">{{ model.displayName }}</div>
                            <NTag size="small">{{ model.name }}</NTag>
                            <NTag v-if="model.supportsTools" size="small" type="success">tools</NTag>
                            <NTag v-if="!model.enabled" size="small" type="warning">已停用</NTag>
                          </div>
                          <div class="mt-1 text-xs leading-5 text-stone-500">
                            {{ model.description || '未填写描述' }}
                          </div>
                          <div class="mt-1 flex flex-wrap gap-3 text-[11px] text-stone-400">
                            <span>temp: {{ model.temperature ?? 0.2 }}</span>
                            <span>max_tokens: {{ model.maxTokens ?? '默认' }}</span>
                            <span>sort: {{ model.sortOrder }}</span>
                          </div>
                        </div>
                        <div class="flex flex-wrap gap-1.5">
                          <NButton
                            size="small"
                            tertiary
                            :loading="testingModelId === model.modelId"
                            @click="testModel(model)"
                          >
                            测试
                          </NButton>
                          <NButton size="small" tertiary @click="openEditModel(model)">编辑</NButton>
                          <NButton size="small" tertiary @click="removeModel(model.modelId)">删除</NButton>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </NCollapseItem>
            </NCollapse>
          </div>
        </section>

      </div>

      <div
        v-if="activeSettingsSection === 'account' || activeSettingsSection === 'diagnostics' || activeSettingsSection === 'about'"
        class="grid min-h-0 auto-rows-fr gap-3"
      >
        <section
          v-if="activeSettingsSection === 'account'"
          class="desktop-panel-strong flex h-full flex-col p-4"
        >
          <div class="mb-3">
            <div class="desktop-section-title">云端账号</div>
            <div class="desktop-section-copy mt-0.5">远程能力依赖云端登录。</div>
          </div>
          <div class="flex flex-1 flex-col">
            <template v-if="cloudSession?.loggedIn">
              <div class="desktop-panel-muted px-3 py-2.5">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div class="text-sm font-medium text-stone-800">
                      {{ cloudSession.user?.display_name || cloudSession.user?.username || '已登录' }}
                    </div>
                    <div class="mt-0.5 text-xs text-stone-500">
                      {{ cloudSession.user?.type || 'normal' }} · org {{ cloudSession.user?.org_id || 'none' }}
                    </div>
                  </div>
                  <NTag size="small" type="success" :bordered="false">已连接</NTag>
                </div>
                <div
                  v-if="showServerUrlDetails"
                  class="mt-2 break-all text-xs text-stone-400"
                >
                  {{ cloudSession.serverUrl }}
                </div>
              </div>
              <div class="desktop-panel-muted mt-3 px-3 py-3">
                <div class="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div class="text-sm font-medium text-stone-800">钉钉文档权限</div>
                    <div class="mt-0.5 text-xs text-stone-500">
                      {{ dingtalkDocsAuthorizationDetail }}
                    </div>
                  </div>
                  <NTag size="small" :type="dingtalkDocsAuthorizationTagType" :bordered="false">
                    {{ dingtalkDocsAuthorizationStatusTag }}
                  </NTag>
                </div>
                <div v-if="dingtalkDocsAuthorizationStatus?.expiresAt" class="mt-2 text-xs text-stone-400">
                  过期时间：{{ dingtalkDocsAuthorizationStatus.expiresAt }}
                </div>
                <div class="mt-3 flex flex-wrap gap-2">
                  <NButton
                    size="small"
                    tertiary
                    :loading="dingtalkDocsAuthorizationLoading"
                    @click="loadDingtalkDocsAuthorizationStatus({ announceErrors: true })"
                  >
                    刷新权限
                  </NButton>
                  <NButton
                    size="small"
                    type="primary"
                    strong
                    secondary
                    :loading="dingtalkDocsAuthorizationLoading"
                    @click="startDingtalkDocsAuthorization"
                  >
                    授权钉钉文档
                  </NButton>
                  <NButton
                    v-if="dingtalkDocsAuthorizationRequest?.authUrl"
                    size="small"
                    tertiary
                    :loading="dingtalkDocsAuthorizationLoading"
                    @click="reopenDingtalkDocsAuthorization"
                  >
                    重新打开浏览器
                  </NButton>
                </div>
              </div>
              <div class="mt-auto flex flex-wrap gap-2 pt-3">
                <NButton size="small" tertiary @click="load">刷新状态</NButton>
                <NButton size="small" type="primary" strong secondary :loading="loggingOutCloud" @click="logoutCloud">
                  退出登录
                </NButton>
              </div>
            </template>
            <template v-else>
              <div class="desktop-panel-muted px-3 py-2.5">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div class="text-sm font-medium text-stone-800">{{ settingsFeedback.cloudDisconnectedTitle }}</div>
                    <div class="mt-0.5 text-xs text-stone-500">
                      {{ settingsFeedback.cloudDisconnectedDescription }}
                    </div>
                  </div>
                  <NTag size="small" type="warning" :bordered="false">{{ settingsFeedback.notLoggedInTag }}</NTag>
                </div>
                <div
                  v-if="showServerUrlDetails && settings?.account?.serverUrl"
                  class="mt-2 break-all text-xs text-stone-400"
                >
                  {{ settingsFeedback.lastServerUrlPrefix }}{{ settings.account.serverUrl }}
                </div>
              </div>
              <div class="mt-auto flex flex-wrap gap-2 pt-3">
                <NButton
                  size="small"
                  type="primary"
                  strong
                  @click="router.push({ path: '/desktop/login', query: { redirect: '/desktop/settings' } })"
                >
                  {{ settingsFeedback.goToLogin }}
                </NButton>
                <NButton size="small" tertiary @click="load">{{ settingsFeedback.refreshStateAction }}</NButton>
              </div>
            </template>
          </div>
        </section>

        <section
          v-if="activeSettingsSection === 'diagnostics'"
          class="desktop-panel-strong flex h-full flex-col p-4"
        >
          <div class="mb-3">
            <div class="desktop-section-title">诊断与更新</div>
            <div class="desktop-section-copy mt-0.5">更新、状态文件和诊断导出。</div>
          </div>
          <div class="grid flex-1 gap-3 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,0.9fr)]">
            <div class="desktop-panel-muted flex flex-col gap-3 px-3 py-3 text-sm text-[var(--desktop-muted)]">
              <div>
                <div class="text-sm font-semibold text-[var(--desktop-text)]">更新状态</div>
                <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">
                  这里显示版本和更新结果。
                </div>
              </div>
              <div class="space-y-2.5">
                <div class="flex items-center justify-between gap-3">
                  <span class="text-xs text-stone-400">当前版本</span>
                  <span class="font-medium text-stone-700">{{ updateInfo?.currentVersion || '加载中' }}</span>
                </div>
                <div class="flex items-center justify-between gap-3">
                  <span class="text-xs text-stone-400">最新版本</span>
                  <span class="text-xs text-stone-600">{{ latestVersionLabel }}</span>
                </div>
                <div class="flex items-center justify-between gap-3">
                  <span class="text-xs text-stone-400">更新状态</span>
                  <span class="text-xs text-stone-600">{{ updateInfo?.detail || '等待检查' }}</span>
                </div>
                <div v-if="updateProgressLabel" class="flex items-center justify-between gap-3">
                  <span class="text-xs text-stone-400">下载进度</span>
                  <span class="text-xs text-stone-600">{{ updateProgressLabel }}</span>
                </div>
              </div>
              <div class="mt-auto flex flex-wrap gap-2">
                <NButton size="small" tertiary :loading="checkingUpdates" @click="checkUpdates">检查更新</NButton>
                <NButton v-if="canInstallUpdate" size="small" type="primary" strong secondary @click="installUpdate">
                  {{ installUpdateActionLabel }}
                </NButton>
                <NButton size="small" tertiary @click="revealStateFile">定位状态文件</NButton>
              </div>
            </div>

            <div class="desktop-panel-muted flex flex-col gap-3 px-3 py-3 text-sm text-[var(--desktop-muted)]">
              <div>
                <div class="text-sm font-semibold text-[var(--desktop-text)]">诊断导出</div>
                <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">
                  导出本地诊断信息。
                </div>
              </div>
              <div class="text-xs leading-6 text-stone-500">
                只导出本地文件，不改设置。
              </div>
              <div class="mt-auto flex flex-wrap gap-2">
                <NButton size="small" type="primary" strong secondary :loading="exporting" @click="exportDiagnostics">
                  导出诊断
                </NButton>
                <NButton size="small" tertiary @click="load">刷新数据</NButton>
              </div>
            </div>
          </div>
        </section>

        <section
          v-if="activeSettingsSection === 'about'"
          class="desktop-panel-strong flex h-full flex-col p-4"
        >
          <div class="mb-3">
            <div class="desktop-section-title">版本与本地数据</div>
          </div>
          <div class="flex flex-1 flex-col justify-between gap-4 text-sm text-[var(--desktop-muted)]">
            <div class="space-y-2.5">
              <div class="flex items-center justify-between">
                <span class="text-xs text-stone-400">当前版本</span>
                <span class="font-medium text-stone-700">{{ updateInfo?.currentVersion || '加载中' }}</span>
              </div>
              <div class="flex items-center justify-between">
                <span class="text-xs text-stone-400">最新版本</span>
                <span class="text-xs text-stone-600">{{ latestVersionLabel }}</span>
              </div>
              <div class="flex items-center justify-between">
                <span class="text-xs text-stone-400">更新状态</span>
                <span class="text-xs text-stone-600">{{ updateInfo?.detail || '正在检查' }}</span>
              </div>
              <div v-if="updateProgressLabel" class="flex items-center justify-between">
                <span class="text-xs text-stone-400">下载进度</span>
                <span class="text-xs text-stone-600">{{ updateProgressLabel }}</span>
              </div>
              <div class="h-px bg-[var(--desktop-border)]" />
              <div class="text-xs leading-6 text-stone-500">
                <span class="text-stone-400">数据目录：</span>{{ localPaths?.desktopHome || '加载中' }}
              </div>
            </div>
            <div class="desktop-panel-muted px-3 py-3">
              <div class="text-sm font-semibold text-[var(--desktop-text)]">帮助入口</div>
              <div class="mt-1 text-xs leading-6 text-[var(--desktop-muted)]">
                命令、快捷键和搜索都在这里。
              </div>
              <div class="mt-3 flex flex-wrap gap-2">
                <NButton size="small" tertiary @click="desktopCommands.openPalette('help')">查看快捷键帮助</NButton>
                <NButton size="small" tertiary @click="desktopCommands.openPalette('commands')">打开命令面板</NButton>
                <NButton size="small" tertiary @click="desktopCommands.openPalette('quick-open')">快速打开</NButton>
                <NButton size="small" tertiary @click="desktopCommands.openPalette('search')">搜索入口</NButton>
              </div>
            </div>
            <div class="flex flex-wrap gap-2">
              <NButton size="small" tertiary :loading="checkingUpdates" @click="checkUpdates">检查更新</NButton>
              <NButton v-if="canInstallUpdate" size="small" type="primary" strong secondary @click="installUpdate">
                {{ installUpdateActionLabel }}
              </NButton>
              <NButton size="small" tertiary @click="openDesktopHome">打开目录</NButton>
              <NButton size="small" tertiary @click="revealStateFile">定位状态文件</NButton>
            </div>
          </div>
        </section>
          </div>
        </div>
      </div>
    </div>
  </div>

    <NModal
      v-model:show="providerModalVisible"
      preset="card"
      :style="{ width: '620px', maxWidth: 'calc(100vw - 32px)' }"
      :title="providerModalTitle"
    >
      <NForm label-placement="top">
        <NFormItem label="内部名称">
          <NInput v-model:value="providerForm.name" placeholder="如：local-openai / local-ollama" />
        </NFormItem>
        <NFormItem label="显示名称">
          <NInput v-model:value="providerForm.displayName" placeholder="如：本地 OpenAI 兼容接口" />
        </NFormItem>
        <NFormItem label="API 类型">
          <NSelect v-model:value="providerForm.apiType" :options="providerApiTypeOptions" />
        </NFormItem>
        <NFormItem label="Base URL">
          <NInput v-model:value="providerForm.baseUrl" placeholder="如：http://127.0.0.1:11434 或 https://api.openai.com/v1" />
        </NFormItem>
        <NFormItem label="API Key">
          <NInput
            v-model:value="providerApiKeyDraft"
            type="password"
            show-password-on="click"
            placeholder="本地免密服务可留空"
          />
        </NFormItem>
        <NFormItem label="启用">
          <NSwitch v-model:value="providerForm.enabled" />
        </NFormItem>
      </NForm>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="providerModalVisible = false">取消</NButton>
          <NButton type="primary" strong :loading="savingProvider" @click="submitProvider">保存</NButton>
        </div>
      </template>
    </NModal>

    <NModal
      v-model:show="modelModalVisible"
      preset="card"
      :style="{ width: '640px', maxWidth: 'calc(100vw - 32px)' }"
      :title="modelModalTitle"
    >
      <NForm label-placement="top">
        <NFormItem label="所属 Provider">
          <NSelect
            v-model:value="modelForm.providerId"
            :options="providers.map((provider) => ({ label: provider.displayName, value: provider.providerId }))"
          />
        </NFormItem>
        <NFormItem label="模型标识">
          <NInput v-model:value="modelForm.name" placeholder="如：gpt-4.1-mini / qwen2.5-coder:7b" />
        </NFormItem>
        <NFormItem label="显示名称">
          <NInput v-model:value="modelForm.displayName" placeholder="如：Qwen 2.5 Coder" />
        </NFormItem>
        <NFormItem label="描述">
          <NInput
            v-model:value="modelForm.description"
            type="textarea"
            :autosize="{ minRows: 2, maxRows: 4 }"
            placeholder="可选，写用途"
          />
        </NFormItem>
        <div class="grid gap-3 md:grid-cols-2">
          <NFormItem label="Temperature">
            <NInputNumber v-model:value="modelForm.temperature" :min="0" :max="2" :step="0.1" />
          </NFormItem>
          <NFormItem label="Max Tokens">
            <NInputNumber v-model:value="modelForm.maxTokens" :min="1" :step="256" />
          </NFormItem>
          <NFormItem label="排序">
            <NInputNumber v-model:value="modelForm.sortOrder" :min="1" :step="10" />
          </NFormItem>
          <NFormItem label="支持工具调用">
            <NSwitch v-model:value="modelForm.supportsTools" />
          </NFormItem>
          <NFormItem label="启用">
            <NSwitch v-model:value="modelForm.enabled" />
          </NFormItem>
        </div>
      </NForm>
      <template #footer>
        <div class="flex justify-end gap-2">
          <NButton @click="modelModalVisible = false">取消</NButton>
          <NButton type="primary" strong :loading="savingModel" @click="submitModel">保存</NButton>
        </div>
      </template>
    </NModal>
  </div>
</template>

<style scoped>
.settings-nav {
  max-height: 100%;
}

.settings-nav-item {
  min-width: 0;
  overflow: hidden;
  border: 1px solid transparent;
  border-radius: 12px;
  padding: 10px;
  transition:
    border-color 0.18s ease,
    background 0.18s ease;
}

.settings-nav-item-head {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
}

.settings-nav-item-active {
  border-color: color-mix(in srgb, var(--desktop-brand) 24%, var(--desktop-border));
  background: var(--desktop-sidebar-active-bg);
}

.settings-nav-item-idle {
  background: var(--desktop-panel);
}

.settings-nav-item-idle:hover {
  border-color: var(--desktop-border);
  background: var(--desktop-sidebar-hover-bg);
}

.settings-nav-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.settings-nav-summary {
  display: inline-flex;
  min-width: 0;
  max-width: 100%;
  flex-shrink: 1;
  align-items: center;
  min-height: 22px;
  padding: 3px 7px;
  border: 1px solid var(--desktop-chip-border);
  border-radius: 10px;
  background: var(--desktop-chip-bg);
  color: var(--desktop-muted);
  font-size: 10px;
  font-weight: 600;
  line-height: 1.35;
  white-space: normal;
  overflow-wrap: anywhere;
  word-break: break-word;
}

.settings-detail-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.settings-detail-summary {
  min-width: 0;
  max-width: min(240px, 42%);
  white-space: normal;
  overflow-wrap: anywhere;
  word-break: break-word;
  line-height: 1.4;
}


.settings-theme-grid {
  display: grid;
  gap: 10px;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
}

.settings-theme-card {
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  padding: 12px;
  background: var(--desktop-panel);
  transition:
    border-color 0.18s ease,
    background 0.18s ease;
}

.settings-theme-card:hover {
  border-color: var(--desktop-border-strong);
}

.settings-theme-card-active {
  border-color: color-mix(in srgb, var(--desktop-brand) 24%, var(--desktop-border));
  background: color-mix(in srgb, var(--desktop-brand-soft) 72%, var(--desktop-panel));
}

.settings-theme-card-idle {
  background: var(--desktop-panel);
}

.settings-theme-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.settings-theme-card-eyebrow {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.settings-theme-card-title {
  margin-top: 4px;
  font-size: 14px;
  font-weight: 650;
  letter-spacing: -0.02em;
  color: var(--desktop-text);
}

.settings-theme-card-status {
  display: inline-flex;
  align-items: center;
  min-height: 22px;
  padding: 0 8px;
  border: 1px solid var(--desktop-chip-border);
  border-radius: 999px;
  background: var(--desktop-chip-bg);
  color: var(--desktop-muted);
  font-size: 11px;
  font-weight: 600;
  white-space: nowrap;
}

.settings-theme-card-logo-wrap {
  display: flex;
  align-items: center;
  min-height: 44px;
  margin-top: 10px;
}

.settings-theme-card-logo {
  max-width: 100%;
  max-height: 36px;
  object-fit: contain;
}

.settings-theme-card-copy {
  margin-top: 8px;
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.6;
}

.settings-theme-card-swatches {
  display: flex;
  gap: 6px;
  margin-top: 10px;
}

.settings-theme-card-swatches span {
  width: 22px;
  height: 22px;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.42);
}

.settings-theme-meta-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
}

.settings-theme-meta-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  background: color-mix(in srgb, var(--desktop-brand) 12%, white 88%);
  color: var(--desktop-brand-strong);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

:deep(.n-form-item-label__text) {
  font-weight: 600;
}

:deep(.n-collapse-item) {
  border-radius: 12px;
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel);
  margin-bottom: 6px;
}

:deep(.n-collapse-item__content-inner) {
  padding-top: 6px;
}

:deep(.n-collapse-item__header-main) {
  min-width: 0;
}
</style>
