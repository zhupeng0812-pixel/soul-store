<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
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
import type {
  DesktopAppPaths,
  DesktopModelApiType,
  DesktopModelConfig,
  DesktopModelProvider,
  DesktopSettings,
  DesktopUpdateCheck,
} from '../types'

const router = useRouter()
const message = useMessage()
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
const settings = ref<DesktopSettings | null>(null)
const updateInfo = ref<DesktopUpdateCheck | null>(null)
const localPaths = ref<DesktopAppPaths | null>(null)
const cloudSession = ref<Awaited<ReturnType<typeof desktopApi.cloud.getSession>> | null>(null)
const draftApiKeys = ref<Record<string, string>>({})
const providerApiKeyDraft = ref('')
const expandedProviders = ref<string[]>([])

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

const themeOptions = [
  { label: '跟随系统', value: 'system' },
  { label: '浅色', value: 'light' },
  { label: '深色', value: 'dark' },
]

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

async function load() {
  loading.value = true
  try {
    const [nextSettings, nextUpdateInfo, nextLocalPaths, nextCloudSession] = await Promise.all([
      desktopApi.settings.get(),
      desktopApi.app.checkForUpdates(),
      desktopApi.app.getPaths(),
      desktopApi.cloud.getSession(),
    ])
    settings.value = nextSettings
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
  } finally {
    loading.value = false
  }
}

async function saveGeneralSettings() {
  if (!settings.value) return
  loading.value = true
  try {
    settings.value = await desktopApi.settings.set({
      onboardingCompleted: settings.value.onboardingCompleted,
      theme: settings.value.theme,
      account: settings.value.account,
      workspace: settings.value.workspace,
    })
    message.success('设置已保存')
  } finally {
    loading.value = false
  }
}

function emitSettingsPreview(nextSettings: DesktopSettings) {
  window.dispatchEvent(new CustomEvent('desktop:settings-updated', { detail: nextSettings }))
}

async function handleThemeChange(theme: string) {
  if (!settings.value) return
  const previousTheme = settings.value.theme
  settings.value.theme = theme
  emitSettingsPreview({ ...settings.value, theme })
  savingTheme.value = true
  try {
    settings.value = await desktopApi.settings.set({ theme })
  } catch (error) {
    settings.value.theme = previousTheme
    emitSettingsPreview({ ...settings.value, theme: previousTheme })
    message.error(error instanceof Error ? error.message : '主题切换失败')
  } finally {
    savingTheme.value = false
  }
}

async function persistModelCatalog(successMessage = '模型目录已保存') {
  if (!settings.value) return
  savingModels.value = true
  try {
    settings.value = await desktopApi.settings.set({
      modelProviders: settings.value.modelProviders,
      models: settings.value.models,
    })
    for (const provider of settings.value.modelProviders) {
      await desktopApi.settings.setSecret(
        provider.apiKeyRef,
        draftApiKeys.value[provider.providerId] || null,
      )
    }
    message.success(successMessage)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '模型目录保存失败')
    throw error
  } finally {
    savingModels.value = false
  }
}

async function saveModelCatalog() {
  await persistModelCatalog('模型目录已保存')
}

async function exportDiagnostics() {
  exporting.value = true
  try {
    const target = await desktopApi.app.exportDiagnostics()
    message.success(`诊断信息已导出到 ${target}`)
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
    message.success('已退出云端账号')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '退出云端失败')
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
    message.warning('请填写 Provider 的必填字段')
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
    await persistModelCatalog(editingProviderId.value ? 'Provider 已更新' : 'Provider 已保存')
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
    message.warning('请填写模型必填字段')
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
    await persistModelCatalog(editingModelId.value ? '模型已更新' : '模型已保存')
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
    message.warning('请先给这个 Provider 添加至少一个模型，再进行连通测试')
    return
  }
  testingProviderId.value = provider.providerId
  try {
    const result = await desktopApi.runtime.testProvider(provider.providerId)
    if (result.ok) {
      message.success(`${provider.displayName} 连通成功`)
    } else {
      message.error(result.detail || 'Provider 连通失败')
    }
  } catch (error) {
    message.error(error instanceof Error ? error.message : 'Provider 连通失败')
  } finally {
    testingProviderId.value = null
  }
}

async function testModel(model: DesktopModelConfig) {
  testingModelId.value = model.modelId
  try {
    const result = await desktopApi.runtime.testModel(model.modelId)
    if (result.ok) {
      message.success(`${model.displayName} 连通成功`)
    } else {
      message.error(result.detail || '模型连通失败')
    }
  } catch (error) {
    message.error(error instanceof Error ? error.message : '模型连通失败')
  } finally {
    testingModelId.value = null
  }
}

onMounted(() => {
  load().catch(() => {})
})
</script>

<template>
  <div v-if="settings" class="desktop-page h-full overflow-auto xl:overflow-hidden">
    <div class="grid min-h-0 flex-1 gap-4 xl:grid-cols-[minmax(0,1.35fr)_360px]">
      <div class="flex min-h-0 flex-col gap-4">
        <div class="grid items-stretch gap-4 lg:grid-cols-2">
          <section class="desktop-panel-strong flex h-full flex-col p-5">
            <div class="mb-4">
              <div class="desktop-section-title">外观</div>
              <div class="desktop-section-copy mt-0.5">主题立即生效，其余高级显示项先收起</div>
            </div>
            <NForm label-placement="top" class="flex flex-1 flex-col">
              <div class="grid gap-x-4 sm:grid-cols-2">
                <NFormItem label="主题">
                  <NSelect
                    v-model:value="settings.theme"
                    :options="themeOptions"
                    :loading="savingTheme"
                    @update:value="handleThemeChange"
                  />
                </NFormItem>
                <NFormItem label="完成 onboarding">
                  <NSwitch v-model:value="settings.onboardingCompleted" />
                </NFormItem>
              </div>
              <div class="mt-auto flex flex-wrap gap-2 pt-4">
                <NButton type="primary" strong :loading="loading" @click="saveGeneralSettings">保存外观</NButton>
                <NButton tertiary :loading="exporting" @click="exportDiagnostics">导出诊断</NButton>
              </div>
            </NForm>
          </section>

          <section class="desktop-panel-strong flex h-full flex-col p-5">
            <div class="mb-4">
              <div class="desktop-section-title">工作区面板</div>
              <div class="desktop-section-copy mt-0.5">创建流程和恢复行为由这里控制</div>
            </div>
            <NForm label-placement="top" class="flex flex-1 flex-col">
              <div class="grid gap-x-4 sm:grid-cols-2">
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
              <div class="desktop-panel-muted mt-auto px-4 py-3 text-sm leading-7 text-[var(--desktop-muted)]">
                默认工作区类型的切换已经移到“工作区”页面头部，这里只保留工作区行为设置。
              </div>
              <div class="mt-4 flex gap-2">
                <NButton type="primary" strong :loading="loading" @click="saveGeneralSettings">保存工作区设置</NButton>
              </div>
            </NForm>
          </section>
        </div>

        <section class="desktop-panel-strong flex min-h-0 flex-1 flex-col p-5">
          <div class="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div class="desktop-section-title">本地模型目录</div>
              <div class="desktop-section-copy mt-0.5">按 Provider → Models 管理本地智能体模型</div>
            </div>
            <div class="flex flex-wrap gap-2">
              <NButton size="small" tertiary @click="openCreateProvider">新增 Provider</NButton>
              <NButton size="small" type="primary" strong :loading="savingModels" @click="saveModelCatalog">保存目录</NButton>
            </div>
          </div>

          <div class="min-h-0 flex-1 overflow-auto pr-1">
            <NEmpty
              v-if="providers.length === 0"
              description="还没有可用 Provider。先添加 OpenAI 兼容接口或 Ollama。"
            />
            <NCollapse v-else v-model:expanded-names="expandedProviders">
              <NCollapseItem
                v-for="provider in providers"
                :key="provider.providerId"
                :name="provider.providerId"
              >
                <template #header>
                  <div class="flex min-w-0 flex-wrap items-center gap-2">
                    <span class="truncate font-medium">{{ provider.displayName }}</span>
                    <NTag size="small" :bordered="false">{{ provider.name }}</NTag>
                    <NTag size="small" type="info" :bordered="false">{{ provider.apiType }}</NTag>
                    <NTag v-if="!provider.enabled" size="small" type="warning" :bordered="false">已停用</NTag>
                    <span class="text-xs text-stone-400">
                      {{ modelsByProvider.get(provider.providerId)?.length || 0 }} 个模型
                    </span>
                  </div>
                </template>
                <div class="space-y-3">
                  <div class="desktop-panel-muted p-4 text-sm text-[var(--desktop-muted)]">
                    <div class="flex flex-wrap items-center justify-between gap-3">
                      <div class="min-w-0">
                        <div class="font-medium text-stone-800">{{ provider.baseUrl }}</div>
                        <div class="mt-0.5 text-xs text-stone-500">API Key 单独保存在本地安全存储中。</div>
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
                    <div class="mt-3 grid gap-3 md:grid-cols-[minmax(0,1fr)_280px]">
                      <div class="grid gap-1.5 text-xs text-stone-500">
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

                  <div class="grid gap-2">
                    <div
                      v-for="model in modelsByProvider.get(provider.providerId) || []"
                      :key="model.modelId"
                      class="desktop-panel-muted px-4 py-3"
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
                            {{ model.description || '暂无描述' }}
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

      <div class="grid min-h-0 auto-rows-fr gap-4">
        <section class="desktop-panel-strong flex h-full flex-col p-5">
          <div class="mb-4">
            <div class="desktop-section-title">云端账号</div>
            <div class="desktop-section-copy mt-0.5">远程工作区与远程会话依赖云端登录态</div>
          </div>
          <div class="flex flex-1 flex-col">
            <template v-if="cloudSession?.loggedIn">
              <div class="desktop-panel-muted px-4 py-3">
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
                <div class="mt-2 break-all text-xs text-stone-400">{{ cloudSession.serverUrl }}</div>
              </div>
              <div class="mt-auto flex flex-wrap gap-2 pt-4">
                <NButton size="small" tertiary @click="load">刷新状态</NButton>
                <NButton size="small" type="primary" strong secondary :loading="loggingOutCloud" @click="logoutCloud">
                  退出登录
                </NButton>
              </div>
            </template>
            <template v-else>
              <div class="desktop-panel-muted px-4 py-3">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div class="text-sm font-medium text-stone-800">未连接云端账号</div>
                    <div class="mt-0.5 text-xs text-stone-500">
                      远端工作区、远端会话和实例技能依赖登录态。
                    </div>
                  </div>
                  <NTag size="small" type="warning" :bordered="false">未登录</NTag>
                </div>
                <div
                  v-if="settings?.account?.serverUrl"
                  class="mt-2 break-all text-xs text-stone-400"
                >
                  上次服务地址：{{ settings.account.serverUrl }}
                </div>
              </div>
              <div class="mt-auto flex flex-wrap gap-2 pt-4">
                <NButton
                  size="small"
                  type="primary"
                  strong
                  @click="router.push({ path: '/desktop/login', query: { redirect: '/desktop/settings' } })"
                >
                  前往登录页
                </NButton>
                <NButton size="small" tertiary @click="load">刷新状态</NButton>
              </div>
            </template>
          </div>
        </section>

        <section class="desktop-panel-strong flex h-full flex-col p-5">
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
                <span class="text-xs text-stone-400">更新状态</span>
                <span class="text-xs text-stone-600">{{ updateInfo?.detail || '正在检查' }}</span>
              </div>
              <div class="h-px bg-[var(--desktop-border)]" />
              <div class="text-xs leading-6 text-stone-500">
                <span class="text-stone-400">数据目录：</span>{{ localPaths?.desktopHome || '加载中' }}
              </div>
            </div>
            <div class="flex flex-wrap gap-2">
              <NButton size="small" tertiary :loading="checkingUpdates" @click="checkUpdates">检查更新</NButton>
              <NButton size="small" tertiary @click="openDesktopHome">打开目录</NButton>
              <NButton size="small" tertiary @click="revealStateFile">定位状态文件</NButton>
            </div>
          </div>
        </section>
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
            placeholder="描述这个模型适合做什么"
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
:deep(.n-collapse-item) {
  border-radius: 16px;
  border: 1px solid var(--desktop-border);
  background: var(--desktop-panel);
  margin-bottom: 8px;
}

:deep(.n-collapse-item__header-main) {
  min-width: 0;
}
</style>
