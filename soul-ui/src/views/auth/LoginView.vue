<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NAlert, NButton, NCard, NForm, NFormItem, NInput, NSelect, NSpin, NTabPane, NTabs, NTag, useMessage } from 'naive-ui'
import { useAuthStore } from '../../stores/auth'
import { clearTokens, ensureAccessToken, getApiBaseUrl, getDefaultApiBaseUrl, isUsingCustomApiBaseUrl, setApiBaseUrl } from '../../api/client'
import { completeDesktopDingtalkLogin, getDingtalkConfig, getDingtalkLoginOptions } from '../../api/auth'
import { normalizeDingtalkBridgeCallbackPath } from '../../router'
import type { DingtalkConfig, DingtalkLoginOption } from '../../types'

declare global {
  interface Window {
    DTFrameLogin: (
      container: { id: string; width: number; height: number },
      params: Record<string, string>,
      successCb: (result: { redirectUrl: string; authCode: string; state: string }) => void,
      errorCb: (errorMsg: string) => void,
    ) => void
  }
}

const router = useRouter()
const route = useRoute()
const message = useMessage()
const auth = useAuthStore()

const username = ref('')
const password = ref('')
const loading = ref(false)
const showServerConfig = ref(false)
const savingServerUrl = ref(false)
const configuredServerUrl = ref(getApiBaseUrl())
const serverUrlDraft = ref(configuredServerUrl.value)
const defaultServerUrl = getDefaultApiBaseUrl()

// 钉钉配置
const loginTab = ref('password')
const dingtalkConfig = ref<DingtalkConfig | null>(null)
const dingtalkOptions = ref<DingtalkLoginOption[]>([])
const selectedDingtalkOrgId = ref<string | null>(null)
const dingtalkLoading = ref(false)
const dingtalkConfigLoading = ref(false)
const dingtalkQrExpired = ref(false)
const dingtalkQrStale = ref(false)
const dingtalkQrErrorMessage = ref('')
const dingtalkProcessingCode = ref<string | null>(null)
const dingtalkConsumedCode = ref<string | null>(null)
const desktopBridgeSuccess = ref(false)
const desktopBridgeMessage = ref('')
const mobileBridgeSuccess = ref(false)
const mobileBridgeMessage = ref('')
const mobileBridgeUrl = ref('')

const CONSUMED_CODE_KEY = 'soul_dingtalk_consumed_code'
const DESKTOP_DINGTALK_STATE_PREFIX = 'soulstore-desktop:'
const MOBILE_DINGTALK_STATE_PREFIX = 'soulstore-mobile:'
const MOBILE_DINGTALK_DEEP_LINK_BASE = ((import.meta.env.VITE_MOBILE_DINGTALK_DEEP_LINK_BASE as string | undefined) || 'soulmobile://auth/dingtalk').trim()

interface ParsedDingtalkState {
  flow: 'web' | 'desktop' | 'mobile'
  orgId: string | null
  redirect: string
  rawState: string
}

function isAuthCodeConsumed(code: string): boolean {
  if (dingtalkConsumedCode.value === code || dingtalkProcessingCode.value === code) return true
  try { return sessionStorage.getItem(CONSUMED_CODE_KEY) === code } catch { return false }
}

function markAuthCodeConsumed(code: string) {
  dingtalkConsumedCode.value = code
  try { sessionStorage.setItem(CONSUMED_CODE_KEY, code) } catch { /* ignore */ }
}

const DINGTALK_QR_STALE_HINT_MS = 90_000
let dingtalkQrStaleTimer: number | null = null
let dingtalkQrGeneration = 0

const hasOrgScopedDingtalk = computed(() => dingtalkOptions.value.length > 0)
const dingtalkEnabled = computed(() => hasOrgScopedDingtalk.value || Boolean(dingtalkConfig.value?.enabled))
const dingtalkOrgSelectOptions = computed(() =>
  dingtalkOptions.value.map((item) => ({ label: item.org_name, value: item.org_id })),
)
const needsOrgSelection = computed(() => hasOrgScopedDingtalk.value && !selectedDingtalkOrgId.value)
const serverUrlSummary = computed(() => configuredServerUrl.value || '默认同源地址 / 构建配置')
const serverUrlStateText = computed(() =>
  isUsingCustomApiBaseUrl() ? '当前使用自定义服务地址' : '当前使用默认服务地址',
)
const hasServerUrlChanges = computed(() => {
  const normalize = (value: string) => value.trim().replace(/\/+$/, '')
  return normalize(serverUrlDraft.value) !== normalize(configuredServerUrl.value)
})

function encodeStateSegment(value: string) {
  return btoa(value).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/g, '')
}

function decodeStateSegment(value: string) {
  const normalized = value.replace(/-/g, '+').replace(/_/g, '/')
  const padded = normalized + '='.repeat((4 - (normalized.length % 4 || 4)) % 4)
  return atob(padded)
}

function buildDingtalkState() {
  const payload = {
    orgId: selectedDingtalkOrgId.value,
    redirect: typeof route.query.redirect === 'string' ? route.query.redirect : '/',
  }
  return `soulstore:${encodeStateSegment(JSON.stringify(payload))}`
}

function parseDingtalkState(raw: unknown): ParsedDingtalkState | null {
  if (typeof raw !== 'string') return null
  if (raw.startsWith(DESKTOP_DINGTALK_STATE_PREFIX)) {
    return {
      flow: 'desktop',
      orgId: null,
      redirect: '/',
      rawState: raw,
    }
  }
  if (raw.startsWith(MOBILE_DINGTALK_STATE_PREFIX)) {
    return {
      flow: 'mobile',
      orgId: null,
      redirect: MOBILE_DINGTALK_DEEP_LINK_BASE,
      rawState: raw,
    }
  }
  if (!raw.startsWith('soulstore:')) return null
  try {
    const decoded = JSON.parse(decodeStateSegment(raw.slice('soulstore:'.length))) as {
      orgId?: string | null
      redirect?: string
    }
    return {
      flow: 'web',
      orgId: decoded.orgId || null,
      redirect: decoded.redirect || '/',
      rawState: raw,
    }
  } catch {
    return null
  }
}

function clearDingtalkQrStaleTimer() {
  if (dingtalkQrStaleTimer !== null) {
    window.clearTimeout(dingtalkQrStaleTimer)
    dingtalkQrStaleTimer = null
  }
}

function resetDingtalkQrState() {
  clearDingtalkQrStaleTimer()
  dingtalkQrExpired.value = false
  dingtalkQrStale.value = false
  dingtalkQrErrorMessage.value = ''
  desktopBridgeSuccess.value = false
  desktopBridgeMessage.value = ''
  mobileBridgeSuccess.value = false
  mobileBridgeMessage.value = ''
  mobileBridgeUrl.value = ''
}

function scheduleDingtalkQrStaleHint() {
  clearDingtalkQrStaleTimer()
  dingtalkQrStaleTimer = window.setTimeout(() => {
    dingtalkQrStale.value = true
  }, DINGTALK_QR_STALE_HINT_MS)
}

function isLikelyQrExpiredMessage(messageText: string) {
  const normalized = String(messageText || '').toLowerCase()
  return /失效|expired|expire|timeout|timed out|refresh/.test(normalized)
}

async function handleDingtalkCallback() {
  const authCode =
    (typeof route.query.authCode === 'string' ? route.query.authCode : null) ||
    (typeof route.query.code === 'string' ? route.query.code : null)
  if (!authCode) return false

  const parsedState = parseDingtalkState(route.query.state)
  const redirect = parsedState?.redirect || '/'

  // Strip authCode from URL immediately to prevent re-processing on reload
  if (route.query.authCode || route.query.code || route.query.state) {
    const cleanQuery: Record<string, string> = {}
    if (typeof route.query.redirect === 'string') cleanQuery.redirect = route.query.redirect
    if (typeof route.query.org_id === 'string') cleanQuery.org_id = route.query.org_id
    await router.replace({
      path: normalizeDingtalkBridgeCallbackPath(route.path, route.query),
      query: Object.keys(cleanQuery).length ? cleanQuery : undefined,
    })
  }

  if (parsedState?.flow === 'desktop') {
    dingtalkLoading.value = true
    return completeDesktopBridge(authCode, parsedState.rawState)
  }
  if (parsedState?.flow === 'mobile') {
    dingtalkLoading.value = true
    return completeMobileBridge(authCode, parsedState.rawState)
  }

  // If already authenticated (e.g., callback succeeded but page reloaded), just redirect
  if (await ensureAccessToken()) {
    await router.replace(redirect)
    return true
  }

  // If this authCode was already consumed (tracked via sessionStorage), skip
  if (isAuthCodeConsumed(authCode)) {
    return false
  }

  const targetOrgId =
    parsedState?.orgId ||
    (typeof route.query.org_id === 'string' ? route.query.org_id : null) ||
    selectedDingtalkOrgId.value

  if (targetOrgId) {
    selectedDingtalkOrgId.value = targetOrgId
  }

  dingtalkLoading.value = true
  return completeDingtalkLogin(authCode, targetOrgId, redirect)
}

function buildMobileBridgeUrl(authCode: string, rawState: string) {
  const query = new URLSearchParams({
    authCode,
    state: rawState,
    source: 'web-bridge',
  })
  return `${MOBILE_DINGTALK_DEEP_LINK_BASE}${MOBILE_DINGTALK_DEEP_LINK_BASE.includes('?') ? '&' : '?'}${query.toString()}`
}

function openMobileBridgeUrl(url: string) {
  if (!url) return
  const link = document.createElement('a')
  link.href = url
  link.rel = 'noopener'
  link.style.display = 'none'
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
}

async function completeMobileBridge(authCode: string, rawState: string) {
  if (!authCode || !rawState) return false
  dingtalkLoading.value = true
  mobileBridgeSuccess.value = false
  mobileBridgeMessage.value = ''
  try {
    const deepLinkUrl = buildMobileBridgeUrl(authCode, rawState)
    markAuthCodeConsumed(authCode)
    resetDingtalkQrState()
    mobileBridgeUrl.value = deepLinkUrl
    mobileBridgeSuccess.value = true
    mobileBridgeMessage.value = '已尝试唤起 Soul Mobile。若未自动返回 App，请点击下方按钮重新打开。'
    message.success('已将钉钉授权回流到 Soul Mobile')
    await nextTick()
    openMobileBridgeUrl(deepLinkUrl)
    return true
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const msg = err.response?.data?.detail ?? 'Soul Mobile 回调桥接失败'
    mobileBridgeSuccess.value = false
    mobileBridgeMessage.value = String(msg)
    message.error(String(msg))
    return false
  } finally {
    if (dingtalkProcessingCode.value === authCode) {
      dingtalkProcessingCode.value = null
    }
    dingtalkLoading.value = false
  }
}

async function completeDesktopBridge(authCode: string, rawState: string) {
  if (!authCode || !rawState) return false
  dingtalkLoading.value = true
  desktopBridgeSuccess.value = false
  desktopBridgeMessage.value = ''
  try {
    const result = await completeDesktopDingtalkLogin(authCode, rawState)
    markAuthCodeConsumed(authCode)
    resetDingtalkQrState()
    desktopBridgeSuccess.value = true
    desktopBridgeMessage.value =
      result.status === 'authorized' || result.status === 'exchanged'
        ? '桌面端登录授权已完成，请返回 SoulStore Desktop 继续。'
        : '桌面端登录状态已更新，请返回 SoulStore Desktop 查看。'
    message.success('桌面端钉钉登录已确认')
    return true
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const msg = err.response?.data?.detail ?? '桌面端钉钉登录回调失败'
    desktopBridgeSuccess.value = false
    desktopBridgeMessage.value = String(msg)
    message.error(String(msg))
    return false
  } finally {
    if (dingtalkProcessingCode.value === authCode) {
      dingtalkProcessingCode.value = null
    }
    dingtalkLoading.value = false
  }
}

onMounted(async () => {
  configuredServerUrl.value = getApiBaseUrl()
  serverUrlDraft.value = configuredServerUrl.value
  try {
    const callbackHandled = await handleDingtalkCallback()
    if (callbackHandled) return
    await loadLoginCapabilities()
  } catch {
    // 获取配置失败，隐藏钉钉 tab
  }
})

async function loadSelectedDingtalkConfig() {
  if (!selectedDingtalkOrgId.value) {
    dingtalkConfig.value = null
    return
  }
  dingtalkConfigLoading.value = true
  try {
    dingtalkConfig.value = await getDingtalkConfig(selectedDingtalkOrgId.value)
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const msg = err.response?.data?.detail ?? '读取钉钉配置失败'
    dingtalkConfig.value = null
    message.error(String(msg))
  } finally {
    dingtalkConfigLoading.value = false
  }
}

async function loadLoginCapabilities(announceErrors = false) {
  resetDingtalkQrState()
  dingtalkOptions.value = []
  dingtalkConfig.value = null

  const preferredOrgId =
    (typeof route.query.org_id === 'string' ? route.query.org_id : null) || selectedDingtalkOrgId.value

  try {
    const options = await getDingtalkLoginOptions()
    dingtalkOptions.value = options.organizations || []

    if (preferredOrgId) {
      const matchedOrg = dingtalkOptions.value.find((item) => item.org_id === preferredOrgId)
      if (matchedOrg) {
        selectedDingtalkOrgId.value = matchedOrg.org_id
        await loadSelectedDingtalkConfig()
        return
      }
    }

    selectedDingtalkOrgId.value = null
    if (dingtalkOptions.value.length === 1) {
      const [firstOrg] = dingtalkOptions.value
      if (firstOrg) {
        selectedDingtalkOrgId.value = firstOrg.org_id
        await loadSelectedDingtalkConfig()
      }
    } else if (dingtalkOptions.value.length === 0) {
      dingtalkConfig.value = await getDingtalkConfig()
    }
  } catch (e: unknown) {
    dingtalkOptions.value = []
    dingtalkConfig.value = null
    selectedDingtalkOrgId.value = null
    if (announceErrors) {
      const err = e as { response?: { data?: { detail?: string } } }
      const msg = err.response?.data?.detail ?? '服务地址已保存，但当前地址暂时不可用'
      message.warning(String(msg))
    }
  }
}

function toggleServerConfig() {
  showServerConfig.value = !showServerConfig.value
  if (showServerConfig.value) {
    serverUrlDraft.value = configuredServerUrl.value
  }
}

function resetServerUrlDraft() {
  serverUrlDraft.value = ''
}

async function saveServerUrl() {
  if (savingServerUrl.value) return
  savingServerUrl.value = true
  try {
    setApiBaseUrl(serverUrlDraft.value)
    clearTokens()
    configuredServerUrl.value = getApiBaseUrl()
    serverUrlDraft.value = configuredServerUrl.value
    password.value = ''
    dingtalkConsumedCode.value = null
    dingtalkProcessingCode.value = null
    await loadLoginCapabilities(true)
    if (loginTab.value === 'dingtalk' && dingtalkEnabled.value) {
      await nextTick()
      initDingtalkQR()
    }
    showServerConfig.value = false
    message.success(
      configuredServerUrl.value
        ? '服务地址已更新'
        : defaultServerUrl
          ? '已恢复为默认服务地址'
          : '已恢复为当前站点默认地址',
    )
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const msg = err.response?.data?.detail ?? (e instanceof Error ? e.message : '保存服务地址失败')
    message.error(String(msg))
  } finally {
    savingServerUrl.value = false
  }
}

async function onSubmit() {
  if (!username.value.trim() || !password.value) {
    message.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    await auth.login(username.value.trim(), password.value)
    message.success('登录成功')
    const redirect = (route.query.redirect as string) || '/'
    router.replace(redirect)
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const msg = err.response?.data?.detail ?? (err instanceof Error ? err.message : '登录失败')
    message.error(String(msg))
  } finally {
    loading.value = false
  }
}

function goIntroduce() {
  router.push('/introduce')
}

function initDingtalkQR() {
  if (!dingtalkConfig.value?.enabled) return
  if (typeof window.DTFrameLogin !== 'function') {
    message.error('钉钉登录 SDK 加载失败')
    return
  }
  if (dingtalkOptions.value.length > 0 && !selectedDingtalkOrgId.value) {
    return
  }

  const container = document.getElementById('dingtalk-qr-container')
  if (container) container.innerHTML = ''
  resetDingtalkQrState()
  scheduleDingtalkQrStaleHint()
  dingtalkQrGeneration += 1
  const qrGeneration = dingtalkQrGeneration

  window.DTFrameLogin(
    { id: 'dingtalk-qr-container', width: 300, height: 300 },
    {
      redirect_uri: encodeURIComponent(dingtalkConfig.value.redirect_uri),
      client_id: dingtalkConfig.value.app_key,
      scope: 'openid',
      response_type: 'code',
      state: buildDingtalkState(),
      prompt: 'consent',
    },
    async (loginResult) => {
      if (qrGeneration !== dingtalkQrGeneration) return
      dingtalkLoading.value = true
      const parsedState = parseDingtalkState(loginResult.state)
      const targetOrgId = parsedState?.orgId || selectedDingtalkOrgId.value
      const redirect = parsedState?.redirect || ((route.query.redirect as string) || '/')
      await completeDingtalkLogin(loginResult.authCode, targetOrgId, redirect)
    },
    (errorMsg) => {
      if (qrGeneration !== dingtalkQrGeneration) return
      clearDingtalkQrStaleTimer()
      if (isLikelyQrExpiredMessage(errorMsg)) {
        dingtalkQrExpired.value = true
        dingtalkQrStale.value = false
        dingtalkQrErrorMessage.value = ''
        message.warning('钉钉二维码已失效，请手动刷新')
        return
      }
      dingtalkQrExpired.value = false
      dingtalkQrErrorMessage.value = String(errorMsg || '未知错误')
      message.error('钉钉登录失败: ' + errorMsg)
    },
  )
}

async function completeDingtalkLogin(authCode: string, orgId: string | null, redirect: string) {
  if (!authCode) return false
  if (isAuthCodeConsumed(authCode) || dingtalkProcessingCode.value === authCode) {
    return false
  }

  dingtalkProcessingCode.value = authCode
  dingtalkLoading.value = true
  try {
    await auth.loginWithDingtalk(authCode, orgId)
    markAuthCodeConsumed(authCode)
    resetDingtalkQrState()
    message.success('登录成功')
    await router.replace(redirect)
    return true
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const msg = err.response?.data?.detail ?? '钉钉登录失败'
    // authCode already consumed (e.g., by the DTFrameLogin callback before page reload) — silent
    if (typeof msg === 'string' && msg.includes('invalidParameter.authCode.notFound')) {
      markAuthCodeConsumed(authCode)
      // If tokens exist from the prior successful attempt, redirect silently
      if (await ensureAccessToken()) {
        await router.replace(redirect)
        return true
      }
      return false
    }
    message.error(String(msg))
    const fallbackQuery: Record<string, string> = {}
    if (typeof route.query.redirect === 'string') fallbackQuery.redirect = route.query.redirect
    if (orgId) fallbackQuery.org_id = orgId
    if (route.path !== '/login' || Object.keys(route.query).length > 0) {
      await router.replace({ path: '/login', query: Object.keys(fallbackQuery).length ? fallbackQuery : undefined })
    }
    return false
  } finally {
    if (dingtalkProcessingCode.value === authCode) {
      dingtalkProcessingCode.value = null
    }
    dingtalkLoading.value = false
  }
}

function refreshDingtalkQr() {
  if (needsOrgSelection.value || dingtalkLoading.value || dingtalkConfigLoading.value) return
  initDingtalkQR()
}

watch(loginTab, (val) => {
  if (val === 'dingtalk') {
    nextTick(() => initDingtalkQR())
  }
})

watch(selectedDingtalkOrgId, async () => {
  if (dingtalkOptions.value.length === 0) return
  await loadSelectedDingtalkConfig()
  if (loginTab.value === 'dingtalk') {
    await nextTick()
    initDingtalkQR()
  }
})

onBeforeUnmount(() => {
  clearDingtalkQrStaleTimer()
})
</script>

<template>
  <div class="login-shell">
    <div class="login-grid">
      <NCard class="login-card" title="SoulStore 登录">
        <template #header-extra>
          <div class="login-card__header-tools">
            <NTag v-if="dingtalkEnabled" size="small" type="success" :bordered="false">DingTalk Ready</NTag>
            <NButton quaternary size="tiny" class="login-card__config-trigger" @click="toggleServerConfig">
              {{ showServerConfig ? '收起配置' : '配置' }}
            </NButton>
          </div>
        </template>

        <NAlert
          v-if="desktopBridgeSuccess"
          type="success"
          class="mb-4"
        >
          {{ desktopBridgeMessage }}
        </NAlert>
        <NAlert
          v-else-if="mobileBridgeSuccess"
          type="success"
          class="mb-4"
        >
          <div>{{ mobileBridgeMessage }}</div>
          <div v-if="mobileBridgeUrl" class="mt-3">
            <NButton size="small" @click="openMobileBridgeUrl(mobileBridgeUrl)">
              打开 Soul Mobile
            </NButton>
          </div>
        </NAlert>
        <NAlert
          v-else-if="desktopBridgeMessage || mobileBridgeMessage"
          type="error"
          class="mb-4"
        >
          {{ desktopBridgeMessage || mobileBridgeMessage }}
        </NAlert>

        <div v-if="showServerConfig" class="login-card__server-config">
          <div class="login-card__server-config-head">
            <div>
              <div class="login-card__server-config-title">服务地址</div>
              <div class="login-card__server-config-hint">{{ serverUrlStateText }}</div>
            </div>
            <div class="login-card__server-config-current">{{ serverUrlSummary }}</div>
          </div>
          <NInput
            v-model:value="serverUrlDraft"
            clearable
            placeholder="留空则沿用默认地址，例如 http://127.0.0.1:8000"
          />
          <div class="login-card__server-config-actions">
            <NButton quaternary size="small" @click="resetServerUrlDraft">恢复默认</NButton>
            <NButton
              secondary
              size="small"
              :disabled="!hasServerUrlChanges"
              :loading="savingServerUrl"
              @click="saveServerUrl"
            >
              保存
            </NButton>
          </div>
        </div>

        <NTabs
          v-if="dingtalkEnabled"
          v-model:value="loginTab"
          type="line"
          animated
        >
          <NTabPane name="password" tab="账号密码">
            <NForm label-placement="top" class="mt-2">
              <NFormItem label="用户名">
                <NInput
                  v-model:value="username"
                  placeholder="请输入用户名"
                  @keyup.enter="onSubmit"
                />
              </NFormItem>
              <NFormItem label="密码">
                <NInput
                  v-model:value="password"
                  type="password"
                  show-password-on="click"
                  placeholder="请输入密码"
                  @keyup.enter="onSubmit"
                />
              </NFormItem>
              <NFormItem>
                <NButton type="primary" block :loading="loading" @click="onSubmit">
                  登录
                </NButton>
              </NFormItem>
            </NForm>
          </NTabPane>
          <NTabPane name="dingtalk" tab="钉钉扫码">
            <NSpin :show="dingtalkLoading || dingtalkConfigLoading" description="登录中...">
              <div class="dingtalk-pane">
                <div v-if="dingtalkOptions.length > 0" class="dingtalk-org-select">
                  <NFormItem label="选择组织">
                    <NSelect
                      v-model:value="selectedDingtalkOrgId"
                      :options="dingtalkOrgSelectOptions"
                      placeholder="请选择要登录的组织"
                    />
                  </NFormItem>
                </div>
                <NAlert
                  v-if="needsOrgSelection"
                  type="info"
                  :show-icon="false"
                  class="mb-4"
                >
                  当前存在多个已启用的组织级钉钉配置，请先选择要登录的组织，再初始化扫码登录。
                </NAlert>
                <NAlert
                  v-else-if="dingtalkQrExpired"
                  type="warning"
                  class="mb-4"
                >
                  当前钉钉二维码已失效，请点击下方“刷新二维码”重新生成。
                </NAlert>
                <NAlert
                  v-else-if="dingtalkQrErrorMessage"
                  type="error"
                  class="mb-4"
                >
                  二维码初始化失败：{{ dingtalkQrErrorMessage }}
                </NAlert>
                <NAlert
                  v-else-if="dingtalkQrStale"
                  type="info"
                  class="mb-4"
                >
                  二维码已显示较久。如果扫码无响应，请手动刷新后再试。
                </NAlert>
                <div id="dingtalk-qr-container" class="dingtalk-qr-container" />
                <p class="dingtalk-hint">
                  {{ needsOrgSelection ? '选择组织后会显示对应的扫码二维码' : '请使用钉钉 App 扫描二维码登录' }}
                </p>
                <div class="dingtalk-actions">
                  <NButton
                    secondary
                    :disabled="needsOrgSelection"
                    :loading="dingtalkLoading || dingtalkConfigLoading"
                    @click="refreshDingtalkQr"
                  >
                    刷新二维码
                  </NButton>
                </div>
              </div>
            </NSpin>
          </NTabPane>
        </NTabs>

        <template v-else>
          <NForm label-placement="top">
            <NFormItem label="用户名">
              <NInput
                v-model:value="username"
                placeholder="请输入用户名"
                @keyup.enter="onSubmit"
              />
            </NFormItem>
            <NFormItem label="密码">
              <NInput
                v-model:value="password"
                type="password"
                show-password-on="click"
                placeholder="请输入密码"
                @keyup.enter="onSubmit"
              />
            </NFormItem>
            <NFormItem>
              <NButton type="primary" block :loading="loading" @click="onSubmit">
                登录
              </NButton>
            </NFormItem>
          </NForm>
        </template>

        <div class="login-card__footer">
          <div class="login-card__footer-copy">
            <div class="login-card__footer-label">第一次使用 SoulStore？</div>
            <div class="login-card__footer-desc">先看项目介绍，再决定登录或申请开通。</div>
          </div>
          <NButton quaternary type="primary" class="login-card__footer-action" @click="goIntroduce">
            查看项目介绍
          </NButton>
        </div>
      </NCard>
    </div>
  </div>
</template>

<style scoped>
.login-shell {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 32px 20px;
  background:
    radial-gradient(circle at top left, rgba(14, 165, 233, 0.16), transparent 30%),
    radial-gradient(circle at bottom right, rgba(34, 197, 94, 0.14), transparent 32%),
    linear-gradient(135deg, #f8fafc 0%, #eef4ff 45%, #f6fbff 100%);
}

.login-grid {
  width: 100%;
  max-width: 420px;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.login-card {
  align-self: center;
  border: 1px solid rgba(148, 163, 184, 0.2);
  border-radius: 28px;
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(12px);
  box-shadow:
    0 28px 80px rgba(15, 23, 42, 0.12),
    inset 0 1px 0 rgba(255, 255, 255, 0.45);
}

.login-card__header-tools {
  display: flex;
  align-items: center;
  gap: 8px;
}

.login-card__config-trigger {
  opacity: 0.72;
}

.login-card__server-config {
  margin-bottom: 18px;
  border: 1px dashed rgba(148, 163, 184, 0.28);
  border-radius: 16px;
  padding: 12px;
  background: rgba(248, 250, 252, 0.75);
}

.login-card__server-config-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.login-card__server-config-title {
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
}

.login-card__server-config-hint,
.login-card__server-config-current {
  font-size: 12px;
  color: #64748b;
}

.login-card__server-config-current {
  max-width: 48%;
  text-align: right;
  word-break: break-all;
}

.login-card__server-config-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 10px;
}

.login-card__footer {
  margin-top: 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  border-top: 1px solid rgba(148, 163, 184, 0.16);
  padding-top: 18px;
}

.login-card__footer-copy {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.login-card__footer-label {
  font-size: 13px;
  font-weight: 700;
  color: #0f172a;
}

.login-card__footer-desc {
  font-size: 13px;
  line-height: 1.6;
  color: #64748b;
}

.dingtalk-pane {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.dingtalk-org-select {
  margin-bottom: 4px;
}

.dingtalk-qr-container {
  min-height: 320px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 20px;
  border: 1px solid rgba(148, 163, 184, 0.16);
  background: #ffffff;
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.7),
    0 14px 32px rgba(15, 23, 42, 0.06);
}

.dingtalk-hint {
  text-align: center;
  color: #64748b;
  font-size: 13px;
}

.dingtalk-actions {
  display: flex;
  justify-content: center;
}

@media (max-width: 640px) {
  .login-shell {
    padding: 16px;
  }

  .login-card__footer {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
