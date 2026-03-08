<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  NButton,
  NCard,
  NForm,
  NFormItem,
  NInput,
  NInputNumber,
  NSelect,
  NSwitch,
  NTag,
  useMessage,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopAppPaths, DesktopModelProfile, DesktopSettings, DesktopUpdateCheck } from '../types'

const message = useMessage()
const loading = ref(false)
const exporting = ref(false)
const checkingUpdates = ref(false)
const settings = ref<DesktopSettings | null>(null)
const updateInfo = ref<DesktopUpdateCheck | null>(null)
const localPaths = ref<DesktopAppPaths | null>(null)
const draftApiKeys = ref<Record<string, string>>({})

function createProfile(): DesktopModelProfile {
  return {
    profileId: crypto.randomUUID(),
    name: '新模型配置',
    providerType: 'openai_compatible',
    baseUrl: 'http://127.0.0.1:11434',
    modelName: '',
    apiKeyRef: `model-key-${Date.now()}`,
    supportsTools: true,
    temperature: 0.2,
    enabled: true,
  }
}

async function load() {
  loading.value = true
  try {
    settings.value = await desktopApi.settings.get()
    updateInfo.value = await desktopApi.app.checkForUpdates()
    localPaths.value = await desktopApi.app.getPaths()
    for (const profile of settings.value.modelProfiles) {
      draftApiKeys.value[profile.profileId] =
        (profile.apiKeyRef && (await desktopApi.settings.getSecret(profile.apiKeyRef))) || ''
    }
  } finally {
    loading.value = false
  }
}

function addProfile() {
  if (!settings.value) return
  settings.value.modelProfiles = [...settings.value.modelProfiles, createProfile()]
}

function removeProfile(profileId: string) {
  if (!settings.value) return
  settings.value.modelProfiles = settings.value.modelProfiles.filter((item) => item.profileId !== profileId)
  delete draftApiKeys.value[profileId]
}

async function save() {
  if (!settings.value) return
  loading.value = true
  try {
    settings.value = await desktopApi.settings.set(settings.value)
    for (const profile of settings.value.modelProfiles) {
      if (profile.apiKeyRef) {
        await desktopApi.settings.setSecret(
          profile.apiKeyRef,
          draftApiKeys.value[profile.profileId] || null,
        )
      }
    }
    message.success('设置已保存')
  } finally {
    loading.value = false
  }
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

onMounted(() => {
  load().catch(() => {})
})
</script>

<template>
  <div v-if="settings" class="grid gap-4">
    <div class="grid gap-4 xl:grid-cols-[minmax(0,1fr)_360px]">
      <NCard title="通用与工作区设置" class="rounded-[2rem]">
        <NForm label-placement="top">
          <NFormItem label="完成 onboarding">
            <NSwitch v-model:value="settings.onboardingCompleted" />
          </NFormItem>
          <NFormItem label="默认工作区类型">
            <NSelect
              v-model:value="settings.defaultWorkspaceType"
              :options="[
                { label: '本地临时工作区', value: 'local_temp' },
                { label: '本地 Shell 工作区', value: 'local_shell' },
              ]"
            />
          </NFormItem>
          <NFormItem label="界面缩放">
            <NInputNumber v-model:value="settings.uiScale" :min="0.8" :max="1.4" :step="0.05" />
          </NFormItem>
          <NFormItem label="语言">
            <NSelect
              v-model:value="settings.locale"
              :options="[
                { label: '简体中文', value: 'zh-CN' },
                { label: 'English', value: 'en-US' },
              ]"
            />
          </NFormItem>
          <NFormItem label="主题">
            <NSelect
              v-model:value="settings.theme"
              :options="[
                { label: '跟随系统', value: 'system' },
                { label: '浅色', value: 'light' },
                { label: '深色', value: 'dark' },
              ]"
            />
          </NFormItem>
          <NFormItem label="启动时恢复上次工作区">
            <NSwitch v-model:value="settings.workspace.reopenLastWorkspaceOnLaunch" />
          </NFormItem>
          <NFormItem label="恢复上次打开的文件页签">
            <NSwitch v-model:value="settings.workspace.restoreTabsOnLaunch" />
          </NFormItem>
          <NFormItem label="关闭未保存文件前提醒">
            <NSwitch v-model:value="settings.workspace.confirmBeforeDiscardingChanges" />
          </NFormItem>
          <div class="flex gap-2">
            <NButton type="primary" strong :loading="loading" @click="save">保存设置</NButton>
            <NButton tertiary :loading="exporting" @click="exportDiagnostics">导出诊断</NButton>
          </div>
        </NForm>
      </NCard>

      <NCard title="版本与本地数据" class="rounded-[2rem]">
        <div class="space-y-4 text-sm leading-7 text-stone-600">
          <div>
            <div class="font-medium text-stone-800">当前版本</div>
            <div>{{ updateInfo?.currentVersion || '加载中' }}</div>
          </div>
          <div>
            <div class="font-medium text-stone-800">更新状态</div>
            <div>{{ updateInfo?.detail || '正在检查' }}</div>
          </div>
          <div>
            <div class="font-medium text-stone-800">本地数据目录</div>
            <div class="break-all">{{ localPaths?.desktopHome || '加载中' }}</div>
          </div>
          <div class="flex flex-wrap gap-2">
            <NButton tertiary :loading="checkingUpdates" @click="checkUpdates">重新检查更新</NButton>
            <NButton tertiary @click="openDesktopHome">打开数据目录</NButton>
            <NButton tertiary @click="revealStateFile">定位状态文件</NButton>
          </div>
        </div>
      </NCard>
    </div>

    <NCard title="模型配置" class="rounded-[2rem]">
      <div class="mb-4 flex items-center justify-between">
        <div class="text-sm text-stone-500">
          Sprint A 只预埋模型配置和安全存储，不做本地 Runtime 执行闭环。
        </div>
        <NButton tertiary @click="addProfile">新增模型配置</NButton>
      </div>
      <div class="grid gap-4">
        <NCard
          v-for="profile in settings.modelProfiles"
          :key="profile.profileId"
          size="small"
          class="rounded-[1.5rem]"
        >
          <div class="mb-3 flex items-center justify-between">
            <div class="flex items-center gap-2">
              <NTag size="small">{{ profile.providerType }}</NTag>
              <span class="text-sm font-medium text-stone-800">{{ profile.name }}</span>
            </div>
            <NButton size="small" tertiary @click="removeProfile(profile.profileId)">删除</NButton>
          </div>
          <div class="grid gap-3 md:grid-cols-2">
            <NFormItem label="显示名称">
              <NInput v-model:value="profile.name" />
            </NFormItem>
            <NFormItem label="提供方">
              <NSelect
                v-model:value="profile.providerType"
                :options="[
                  { label: 'OpenAI 兼容', value: 'openai_compatible' },
                  { label: 'Ollama', value: 'ollama' },
                ]"
              />
            </NFormItem>
            <NFormItem label="Base URL">
              <NInput v-model:value="profile.baseUrl" placeholder="http://127.0.0.1:11434 或 https://api.openai.com/v1" />
            </NFormItem>
            <NFormItem label="模型名称">
              <NInput v-model:value="profile.modelName" placeholder="gpt-4.1-mini / qwen2.5-coder" />
            </NFormItem>
            <NFormItem label="温度">
              <NInputNumber v-model:value="profile.temperature" :min="0" :max="2" :step="0.1" />
            </NFormItem>
            <NFormItem label="支持工具提议">
              <NSwitch v-model:value="profile.supportsTools" />
            </NFormItem>
            <NFormItem label="API Key" class="md:col-span-2">
              <NInput
                v-model:value="draftApiKeys[profile.profileId]"
                type="password"
                show-password-on="click"
                placeholder="如为本地免密服务可留空"
              />
            </NFormItem>
          </div>
        </NCard>
      </div>
    </NCard>
  </div>
</template>
