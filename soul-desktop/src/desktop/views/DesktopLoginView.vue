<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NForm,
  NFormItem,
  NInput,
  NPopover,
  NSelect,
  NSpin,
  NTabPane,
  NTabs,
  NTag,
  useMessage,
} from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { ciqtekThemeAssets, normalizeDesktopThemePreset, type DesktopThemePreset } from '../theme-presets'
import type {
  DesktopCloudSession,
  DesktopDingtalkConfig,
  DesktopDingtalkDesktopLoginStart,
  DesktopDingtalkLoginOption,
} from '../types'
import {
  buildDingtalkState,
  isLikelyQrExpiredMessage,
  parseDingtalkState,
} from '../utils/dingtalk-auth.mjs'
import {
  DEFAULT_CLOUD_SERVER_URL,
  resolveDesktopCloudServerUrl,
} from '../../shared/cloud-config.mjs'

declare global {
  interface Window {
    DTFrameLogin?: (
      container: { id: string; width: number; height: number },
      params: Record<string, string>,
      successCb: (result: { redirectUrl: string; authCode: string; state: string }) => void,
      errorCb: (errorMsg: string) => void,
    ) => void
  }
}

const DINGTALK_QR_STALE_HINT_MS = 90_000
const DINGTALK_STATUS_POLL_MS = 1500
const DINGTALK_SDK_SRC = 'https://g.alicdn.com/dingding/h5-dingtalk-login/0.21.0/ddlogin.js'

const router = useRouter()
const route = useRoute()
const message = useMessage()

const loading = ref(true)
const submitting = ref(false)
const loggingOut = ref(false)
const savingServerUrl = ref(false)
const cloudSession = ref<DesktopCloudSession | null>(null)
const loginTab = ref('password')
const activeThemePreset = ref<DesktopThemePreset>('default')
const serverConfigExpanded = ref(false)

const dingtalkConfig = ref<DesktopDingtalkConfig | null>(null)
const dingtalkOptions = ref<DesktopDingtalkLoginOption[]>([])
const selectedDingtalkOrgId = ref<string | null>(null)
const dingtalkDesktopLogin = ref<DesktopDingtalkDesktopLoginStart | null>(null)
const dingtalkLoading = ref(false)
const dingtalkDiscoveryLoading = ref(false)
const dingtalkConfigLoading = ref(false)
const dingtalkQrExpired = ref(false)
const dingtalkQrStale = ref(false)
const dingtalkQrErrorMessage = ref('')
const dingtalkStatusMessage = ref('')
const dingtalkProcessingCode = ref<string | null>(null)
const dingtalkConsumedCode = ref<string | null>(null)

const form = reactive({
  serverUrl: DEFAULT_CLOUD_SERVER_URL,
  username: '',
  password: '',
})

const CUSTOM_SERVER_URL_OPTION = '__custom__'
const builtinServerOptions = [
  { label: '正式环境 · soulstore.ciqtek.com', value: DEFAULT_CLOUD_SERVER_URL },
  { label: '测试环境 · 119.45.132.93:8000', value: 'http://119.45.132.93:8000' },
  { label: '本地调试 · 127.0.0.1:8000', value: 'http://127.0.0.1:8000' },
]

let dingtalkQrStaleTimer: number | null = null
let dingtalkStatusPollTimer: number | null = null
let dingtalkQrGeneration = 0
let dingtalkDiscoveryTimer: number | null = null
let dingtalkDiscoveryToken = 0
let dingtalkConfigToken = 0
let dingtalkFlowToken = 0
let ignoreNextOrgWatch = false
let dingtalkSdkPromise: Promise<void> | null = null
let dingtalkExchangeInFlight = false

function logDingtalkDesktopFlow(phase: string, payload: Record<string, unknown> = {}) {
  if (!import.meta.env.DEV) return
  console.warn(
    `[desktop-dingtalk] ${JSON.stringify({
      phase,
      ts: new Date().toISOString(),
      ...payload,
    })}`,
  )
}

function normalizeRedirect(value: unknown) {
  return typeof value === 'string' && value.startsWith('/desktop')
    ? value
    : '/desktop/workspaces'
}

function currentServerUrl() {
  return form.serverUrl.trim()
}

function resolveErrorMessage(error: unknown, fallback: string) {
  return error instanceof Error ? error.message : fallback
}

function applyThemeSettings(settings: { themePreset?: string | null } | null | undefined) {
  activeThemePreset.value = normalizeDesktopThemePreset(settings?.themePreset)
}

function handleSettingsUpdated(event: Event) {
  const nextSettings = (event as CustomEvent<{ themePreset?: string | null } | null>).detail
  applyThemeSettings(nextSettings)
}

const redirectTarget = computed(() => normalizeRedirect(route.query.redirect))
const requestedOrgId = computed(() =>
  typeof route.query.org_id === 'string' ? route.query.org_id : null,
)
const showDingtalkTabs = computed(
  () =>
    Boolean(currentServerUrl()) &&
    (Boolean(dingtalkConfig.value?.enabled) || dingtalkOptions.value.length > 0),
)
const needsOrgSelection = computed(
  () => dingtalkOptions.value.length > 0 && !selectedDingtalkOrgId.value,
)
const dingtalkOrgSelectOptions = computed(() =>
  dingtalkOptions.value.map((item) => ({ label: item.orgName, value: item.orgId })),
)
const usesLegacyDingtalkQr = computed(() => dingtalkDesktopLogin.value?.mode === 'legacy')
const primaryActionLabel = computed(() =>
  redirectTarget.value === '/desktop/workspaces' ? '进入工作区' : '继续之前的操作',
)
const accountName = computed(
  () => cloudSession.value?.user?.display_name || cloudSession.value?.user?.username || '已连接账号',
)
const serverUrlSummary = computed(() => currentServerUrl() || DEFAULT_CLOUD_SERVER_URL)
const serverOptionItems = computed(() => {
  const options = [...builtinServerOptions]
  const current = currentServerUrl()
  if (current && !options.some((item) => item.value === current)) {
    options.unshift({
      label: `当前地址 · ${current}`,
      value: current,
    })
  }
  options.push({ label: '自定义地址', value: CUSTOM_SERVER_URL_OPTION })
  return options
})
const selectedServerOption = computed(() => {
  const current = currentServerUrl()
  if (!current) return DEFAULT_CLOUD_SERVER_URL
  return serverOptionItems.value.some((item) => item.value === current)
    ? current
    : CUSTOM_SERVER_URL_OPTION
})

function clearDingtalkDiscoveryTimer() {
  if (dingtalkDiscoveryTimer !== null) {
    window.clearTimeout(dingtalkDiscoveryTimer)
    dingtalkDiscoveryTimer = null
  }
}

async function saveServerUrlPreference(options: { announce?: boolean; collapse?: boolean } = {}) {
  const normalized = currentServerUrl()
  if (!normalized) {
    message.warning('请先填写 SoulStore 服务地址')
    return false
  }
  savingServerUrl.value = true
  try {
    const nextSettings = await desktopApi.settings.set({
      account: {
        serverUrl: normalized,
      },
    })
    form.serverUrl = resolveDesktopCloudServerUrl(nextSettings.account?.serverUrl || normalized)
    if (!cloudSession.value?.loggedIn) {
      await discoverDingtalk(false)
    }
    if (options.collapse) {
      serverConfigExpanded.value = false
    }
    if (options.announce !== false) {
      message.success('服务地址已保存')
    }
    return true
  } catch (error) {
    message.error(error instanceof Error ? error.message : '保存服务地址失败')
    return false
  } finally {
    savingServerUrl.value = false
  }
}

function applyServerOption(value: string | null) {
  if (!value) return
  if (value === CUSTOM_SERVER_URL_OPTION) {
    serverConfigExpanded.value = true
    return
  }
  form.serverUrl = value
  void saveServerUrlPreference({ announce: true, collapse: true })
}

function resetServerUrlToDefault() {
  form.serverUrl = DEFAULT_CLOUD_SERVER_URL
  void saveServerUrlPreference({ announce: true, collapse: true })
}

function clearDingtalkQrStaleTimer() {
  if (dingtalkQrStaleTimer !== null) {
    window.clearTimeout(dingtalkQrStaleTimer)
    dingtalkQrStaleTimer = null
  }
}

function clearDingtalkStatusPollTimer() {
  if (dingtalkStatusPollTimer !== null) {
    window.clearTimeout(dingtalkStatusPollTimer)
    dingtalkStatusPollTimer = null
  }
}

function clearDingtalkQrContainer() {
  const container = document.getElementById('dingtalk-qr-container')
  if (container) container.innerHTML = ''
}

function setSelectedDingtalkOrgSilently(orgId: string | null) {
  ignoreNextOrgWatch = true
  selectedDingtalkOrgId.value = orgId
}

function resetDingtalkQrState(clearContainer = false) {
  dingtalkFlowToken += 1
  clearDingtalkQrStaleTimer()
  clearDingtalkStatusPollTimer()
  dingtalkDesktopLogin.value = null
  dingtalkQrExpired.value = false
  dingtalkQrStale.value = false
  dingtalkQrErrorMessage.value = ''
  dingtalkStatusMessage.value = ''
  if (clearContainer) clearDingtalkQrContainer()
}

function resetDingtalkDiscovery() {
  dingtalkOptions.value = []
  dingtalkConfig.value = null
  setSelectedDingtalkOrgSilently(null)
  if (loginTab.value === 'dingtalk') loginTab.value = 'password'
  resetDingtalkQrState(true)
}

function scheduleDingtalkQrStaleHint() {
  clearDingtalkQrStaleTimer()
  dingtalkQrStaleTimer = window.setTimeout(() => {
    dingtalkQrStale.value = true
  }, DINGTALK_QR_STALE_HINT_MS)
}

function scheduleDingtalkStatusPoll(flowToken: number, delayMs = DINGTALK_STATUS_POLL_MS) {
  clearDingtalkStatusPollTimer()
  dingtalkStatusPollTimer = window.setTimeout(() => {
    pollDingtalkDesktopStatus(flowToken).catch(() => {})
  }, delayMs)
}

async function ensureDingtalkSdk() {
  if (typeof window.DTFrameLogin === 'function') return
  if (dingtalkSdkPromise) return dingtalkSdkPromise
  dingtalkSdkPromise = new Promise<void>((resolve, reject) => {
    const existing = document.querySelector<HTMLScriptElement>('script[data-dingtalk-sdk="true"]')
    const onLoad = () => {
      if (typeof window.DTFrameLogin === 'function') {
        resolve()
      } else {
        dingtalkSdkPromise = null
        reject(new Error('钉钉登录 SDK 未正确加载'))
      }
    }
    const onError = () => {
      dingtalkSdkPromise = null
      reject(new Error('钉钉登录 SDK 加载失败'))
    }
    if (existing) {
      existing.addEventListener('load', onLoad, { once: true })
      existing.addEventListener('error', onError, { once: true })
      return
    }
    const script = document.createElement('script')
    script.src = DINGTALK_SDK_SRC
    script.async = true
    script.dataset.dingtalkSdk = 'true'
    script.addEventListener('load', onLoad, { once: true })
    script.addEventListener('error', onError, { once: true })
    document.head.appendChild(script)
  })
  return dingtalkSdkPromise
}

async function loadSelectedDingtalkConfig(announceErrors = true) {
  if (!currentServerUrl() || !selectedDingtalkOrgId.value) {
    dingtalkConfig.value = null
    return
  }
  const currentToken = ++dingtalkConfigToken
  dingtalkConfigLoading.value = true
  try {
    const config = await desktopApi.cloud.getDingtalkConfig(
      currentServerUrl(),
      selectedDingtalkOrgId.value,
    )
    if (currentToken !== dingtalkConfigToken) return
    dingtalkConfig.value = config
  } catch (error) {
    if (currentToken !== dingtalkConfigToken) return
    dingtalkConfig.value = null
    if (announceErrors) {
      message.error(error instanceof Error ? error.message : '读取钉钉配置失败')
    }
  } finally {
    if (currentToken === dingtalkConfigToken) {
      dingtalkConfigLoading.value = false
    }
  }
}

async function discoverDingtalk(announceErrors = false) {
  const serverUrl = currentServerUrl()
  if (!serverUrl) {
    resetDingtalkDiscovery()
    return
  }

  const currentToken = ++dingtalkDiscoveryToken
  dingtalkDiscoveryLoading.value = true
  resetDingtalkQrState(true)

  try {
    const options = await desktopApi.cloud.getDingtalkLoginOptions(serverUrl)
    if (currentToken !== dingtalkDiscoveryToken) return
    dingtalkOptions.value = options.organizations || []

    if (dingtalkOptions.value.length > 0) {
      const matchedOrg =
        requestedOrgId.value
          ? dingtalkOptions.value.find((item) => item.orgId === requestedOrgId.value) || null
          : null
      const autoSelected =
        matchedOrg || (dingtalkOptions.value.length === 1 ? dingtalkOptions.value[0] : null)
      if (autoSelected) {
        setSelectedDingtalkOrgSilently(autoSelected.orgId)
        await loadSelectedDingtalkConfig(false)
      } else {
        dingtalkConfig.value = null
      }
    } else {
      setSelectedDingtalkOrgSilently(null)
      dingtalkConfig.value = await desktopApi.cloud.getDingtalkConfig(serverUrl)
    }

    if (loginTab.value === 'dingtalk' && showDingtalkTabs.value) {
      await nextTick()
      await initDingtalkQr()
    }
  } catch (error) {
    if (currentToken !== dingtalkDiscoveryToken) return
    resetDingtalkDiscovery()
    if (announceErrors) {
      message.error(error instanceof Error ? error.message : '加载钉钉登录配置失败')
    }
  } finally {
    if (currentToken === dingtalkDiscoveryToken) {
      dingtalkDiscoveryLoading.value = false
    }
  }
}

function scheduleDingtalkDiscovery(announceErrors = false) {
  clearDingtalkDiscoveryTimer()
  if (!currentServerUrl()) {
    resetDingtalkDiscovery()
    return
  }
  dingtalkDiscoveryTimer = window.setTimeout(() => {
    discoverDingtalk(announceErrors).catch(() => {})
  }, 350)
}

async function completeDingtalkLogin(authCode: string, orgId: string | null, redirect: string) {
  if (!authCode) return false
  if (dingtalkConsumedCode.value === authCode || dingtalkProcessingCode.value === authCode) {
    return false
  }
  if (!currentServerUrl()) {
    message.warning('请先填写 SoulStore 服务地址')
    return false
  }

  dingtalkProcessingCode.value = authCode
  dingtalkLoading.value = true

  try {
    cloudSession.value = await desktopApi.cloud.loginWithDingtalk({
      serverUrl: currentServerUrl(),
      authCode,
      orgId,
    })
    dingtalkConsumedCode.value = authCode
    form.password = ''
    resetDingtalkQrState(true)
    message.success('云端登录成功')
    await router.replace(normalizeRedirect(redirect))
    return true
  } catch (error) {
    const msg = error instanceof Error ? error.message : '钉钉登录失败'
    message.error(String(msg))
    return false
  } finally {
    if (dingtalkProcessingCode.value === authCode) {
      dingtalkProcessingCode.value = null
    }
    dingtalkLoading.value = false
  }
}

async function handleDingtalkCallback() {
  const authCode =
    (typeof route.query.authCode === 'string' ? route.query.authCode : null) ||
    (typeof route.query.code === 'string' ? route.query.code : null)
  if (!authCode) return false

  const parsedState = parseDingtalkState(route.query.state)
  const targetOrgId =
    parsedState?.orgId ||
    (typeof route.query.org_id === 'string' ? route.query.org_id : null) ||
    selectedDingtalkOrgId.value

  if (targetOrgId) {
    setSelectedDingtalkOrgSilently(targetOrgId)
  }

  return completeDingtalkLogin(
    authCode,
    targetOrgId,
    parsedState?.redirect || redirectTarget.value,
  )
}

async function exchangeDingtalkDesktopLogin(flowToken: number) {
  const login = dingtalkDesktopLogin.value
  if (!login || !login.loginId || !login.pollToken || dingtalkExchangeInFlight) return

  logDingtalkDesktopFlow('exchange.start', {
    flowToken,
    loginId: login.loginId,
  })
  dingtalkExchangeInFlight = true
  dingtalkLoading.value = true
  try {
    dingtalkStatusMessage.value = '授权已确认，正在登录云端...'
    cloudSession.value = await desktopApi.cloud.exchangeDingtalkDesktopLogin({
      serverUrl: currentServerUrl(),
      loginId: login.loginId,
      pollToken: login.pollToken,
    })
    if (flowToken !== dingtalkFlowToken) return
    logDingtalkDesktopFlow('exchange.success', {
      flowToken,
      loginId: login.loginId,
    })
    form.password = ''
    resetDingtalkQrState(true)
    message.success('云端登录成功')
    await router.replace(normalizeRedirect(login.redirect || redirectTarget.value))
  } catch (error) {
    logDingtalkDesktopFlow('exchange.error', {
      flowToken,
      loginId: login.loginId,
      error: error instanceof Error ? error.message : String(error),
    })
    const msg = error instanceof Error ? error.message : '桌面钉钉登录结果交换失败'
    if (flowToken === dingtalkFlowToken) {
      dingtalkStatusMessage.value = String(msg)
    }
    message.error(String(msg))
  } finally {
    dingtalkExchangeInFlight = false
    dingtalkLoading.value = false
  }
}

async function pollDingtalkDesktopStatus(flowToken: number) {
  const login = dingtalkDesktopLogin.value
  if (!login || !login.loginId || !login.pollToken || flowToken !== dingtalkFlowToken || !currentServerUrl()) return

  try {
    const status = await desktopApi.cloud.getDingtalkDesktopLoginStatus({
      serverUrl: currentServerUrl(),
      loginId: login.loginId,
      pollToken: login.pollToken,
    })
    if (!dingtalkDesktopLogin.value || flowToken !== dingtalkFlowToken) return

    if (status.status === 'authorized') {
      logDingtalkDesktopFlow('status.authorized', {
        flowToken,
        loginId: login.loginId,
      })
      await exchangeDingtalkDesktopLogin(flowToken)
      return
    }

    if (status.status === 'exchanged') {
      logDingtalkDesktopFlow('status.exchanged', {
        flowToken,
        loginId: login.loginId,
      })
      dingtalkStatusMessage.value = '该桌面登录结果已被消费，请刷新二维码后重试。'
      return
    }

    if (status.status === 'expired') {
      logDingtalkDesktopFlow('status.expired', {
        flowToken,
        loginId: login.loginId,
        errorMessage: status.errorMessage || null,
      })
      clearDingtalkStatusPollTimer()
      dingtalkQrExpired.value = true
      dingtalkStatusMessage.value = status.errorMessage || '二维码已过期，请刷新后重试。'
      return
    }

    if (status.errorMessage) {
      dingtalkStatusMessage.value = status.errorMessage
    }
    scheduleDingtalkStatusPoll(flowToken)
  } catch (error) {
    logDingtalkDesktopFlow('status.error', {
      flowToken,
      loginId: login.loginId,
      error: error instanceof Error ? error.message : String(error),
    })
    if (flowToken !== dingtalkFlowToken) return
    const msg = error instanceof Error ? error.message : '读取桌面钉钉登录状态失败'
    if (isLikelyQrExpiredMessage(msg)) {
      clearDingtalkStatusPollTimer()
      dingtalkQrExpired.value = true
      dingtalkStatusMessage.value = '二维码已过期，请刷新后重试。'
      return
    }
    dingtalkStatusMessage.value = String(msg)
    scheduleDingtalkStatusPoll(flowToken, DINGTALK_STATUS_POLL_MS * 2)
  }
}

async function openDingtalkBrowserLogin(
  login: DesktopDingtalkDesktopLoginStart,
  flowToken: number,
) {
  if (!login.authUrl) {
    const msg = '当前服务未返回可用的钉钉授权地址，请刷新后重试'
    if (flowToken === dingtalkFlowToken) {
      dingtalkStatusMessage.value = msg
    }
    message.error(msg)
    return
  }
  try {
    await desktopApi.app.openExternal(login.authUrl)
    if (flowToken === dingtalkFlowToken) {
      dingtalkStatusMessage.value = '已在系统默认浏览器打开钉钉授权，完成后桌面端会自动继续登录。'
    }
  } catch (error) {
    const msg = error instanceof Error ? error.message : '打开系统浏览器失败'
    if (flowToken === dingtalkFlowToken) {
      dingtalkStatusMessage.value = '打开系统浏览器失败，请点击下方按钮重试。'
    }
    message.error(String(msg))
  }
}

async function renderLegacyDingtalkQr(
  login: DesktopDingtalkDesktopLoginStart,
  qrGeneration: number,
  flowToken: number,
) {
  try {
    await ensureDingtalkSdk()
  } catch (error) {
    message.error(resolveErrorMessage(error, '閽夐拤鐧诲綍 SDK 鍔犺浇澶辫触'))
    return
  }

  window.DTFrameLogin?.(
    { id: 'dingtalk-qr-container', width: 300, height: 300 },
    {
      redirect_uri: encodeURIComponent(login.redirectUri),
      client_id: login.appKey,
      scope: 'openid',
      response_type: 'code',
      state: buildDingtalkState({
        orgId: selectedDingtalkOrgId.value,
        redirect: redirectTarget.value,
      }),
      prompt: 'consent',
    },
    async (result) => {
      if (qrGeneration !== dingtalkQrGeneration || flowToken !== dingtalkFlowToken) return
      logDingtalkDesktopFlow('qr.callback.success', {
        flowToken,
        hasAuthCode: Boolean(result.authCode),
        hasState: Boolean(result.state),
      })
      const parsedState = parseDingtalkState(result.state)
      await completeDingtalkLogin(
        result.authCode,
        parsedState?.orgId || selectedDingtalkOrgId.value,
        parsedState?.redirect || redirectTarget.value,
      )
    },
    (errorMsg) => {
      if (qrGeneration !== dingtalkQrGeneration || flowToken !== dingtalkFlowToken) return
      logDingtalkDesktopFlow('qr.callback.error', {
        flowToken,
        error: String(errorMsg || 'unknown'),
      })
      clearDingtalkQrStaleTimer()
      clearDingtalkStatusPollTimer()
      if (isLikelyQrExpiredMessage(errorMsg)) {
        dingtalkQrExpired.value = true
        dingtalkQrStale.value = false
        dingtalkQrErrorMessage.value = ''
        dingtalkStatusMessage.value = '浜岀淮鐮佸凡杩囨湡锛岃鍒锋柊鍚庨噸璇曘€?'
        message.warning('閽夐拤浜岀淮鐮佸凡杩囨湡锛岃鎵嬪姩鍒锋柊')
        return
      }
      dingtalkQrErrorMessage.value = String(errorMsg || '鏈煡閿欒')
      message.error(`閽夐拤鐧诲綍澶辫触: ${String(errorMsg || '鏈煡閿欒')}`)
    },
  )
}

async function initDingtalkQr(options: { forceNew?: boolean } = {}) {
  if (!dingtalkConfig.value?.enabled || needsOrgSelection.value || !currentServerUrl()) return

  const existingLogin = dingtalkDesktopLogin.value
  if (
    !options.forceNew &&
    existingLogin?.mode === 'desktop' &&
    existingLogin.loginId &&
    existingLogin.pollToken &&
    !dingtalkQrExpired.value
  ) {
    scheduleDingtalkQrStaleHint()
    scheduleDingtalkStatusPoll(dingtalkFlowToken, 300)
    return
  }

  clearDingtalkQrContainer()
  resetDingtalkQrState()
  scheduleDingtalkQrStaleHint()
  dingtalkQrGeneration += 1
  const qrGeneration = dingtalkQrGeneration
  const flowToken = dingtalkFlowToken

  try {
    dingtalkLoading.value = true
    const login = await desktopApi.cloud.startDingtalkDesktopLogin({
      serverUrl: currentServerUrl(),
      orgId: selectedDingtalkOrgId.value,
      redirect: redirectTarget.value,
    })
    if (qrGeneration !== dingtalkQrGeneration || flowToken !== dingtalkFlowToken) {
      return
    }

    dingtalkDesktopLogin.value = login
    logDingtalkDesktopFlow('qr.started', {
      flowToken,
      mode: login.mode,
      loginId: login.loginId,
      hasState: Boolean(login.state),
      orgId: login.orgId || null,
      hasAuthUrl: Boolean(login.authUrl),
    })

    if (login.mode === 'legacy') {
      dingtalkStatusMessage.value =
        '当前服务端未提供 desktop 钉钉事务接口，已回退到兼容二维码模式。'
      await renderLegacyDingtalkQr(login, qrGeneration, flowToken)
      return
    }

    dingtalkStatusMessage.value = '正在系统默认浏览器中打开钉钉授权...'
    scheduleDingtalkStatusPoll(flowToken)
    await openDingtalkBrowserLogin(login, flowToken)
  } catch (error) {
    if (qrGeneration !== dingtalkQrGeneration || flowToken !== dingtalkFlowToken) return
    dingtalkQrErrorMessage.value = resolveErrorMessage(error, '初始化桌面钉钉登录失败')
    message.error(String(dingtalkQrErrorMessage.value))
  } finally {
    dingtalkLoading.value = false
  }
}

async function refreshDingtalkQr() {
  if (!currentServerUrl()) {
    message.warning('请先填写 SoulStore 服务地址')
    return
  }
  if (needsOrgSelection.value || dingtalkLoading.value || dingtalkConfigLoading.value) return
  await initDingtalkQr({ forceNew: true })
}

async function reopenDingtalkBrowser() {
  if (!currentServerUrl()) {
    message.warning('璇峰厛濉啓 SoulStore 鏈嶅姟鍦板潃')
    return
  }
  if (needsOrgSelection.value || dingtalkLoading.value || dingtalkConfigLoading.value) return

  const login = dingtalkDesktopLogin.value
  if (!login || login.mode !== 'desktop') {
    await initDingtalkQr({ forceNew: true })
    return
  }

  scheduleDingtalkQrStaleHint()
  scheduleDingtalkStatusPoll(dingtalkFlowToken, 300)
  await openDingtalkBrowserLogin(login, dingtalkFlowToken)
}

async function load() {
  loading.value = true
  try {
    const [session, settings] = await Promise.all([
      desktopApi.cloud.getSession(),
      desktopApi.settings.get(),
    ])
    cloudSession.value = session
    applyThemeSettings(settings as { themePreset?: string | null })
    form.serverUrl = resolveDesktopCloudServerUrl(session.serverUrl || settings.account?.serverUrl)
    serverConfigExpanded.value = false
    form.username = session.user?.username || ''

    const callbackHandled = await handleDingtalkCallback()
    if (!callbackHandled && !session.loggedIn) {
      await discoverDingtalk(false)
    }
  } catch (error) {
    message.error(error instanceof Error ? error.message : '加载云端登录状态失败')
  } finally {
    loading.value = false
  }
}

async function submitPasswordLogin() {
  if (!currentServerUrl() || !form.username.trim() || !form.password.trim()) {
    message.warning('请完整填写服务地址、用户名和密码')
    return
  }
  submitting.value = true
  try {
    cloudSession.value = await desktopApi.cloud.login({
      serverUrl: currentServerUrl(),
      username: form.username.trim(),
      password: form.password,
    })
    form.password = ''
    message.success('云端登录成功')
    await router.replace(redirectTarget.value)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '云端登录失败')
  } finally {
    submitting.value = false
  }
}

async function logout() {
  loggingOut.value = true
  try {
    await desktopApi.cloud.logout()
    cloudSession.value = await desktopApi.cloud.getSession()
    form.password = ''
    resetDingtalkQrState(true)
    message.success('已退出当前云端账号')
    await discoverDingtalk(false)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '退出登录失败')
  } finally {
    loggingOut.value = false
  }
}

watch(
  () => form.serverUrl,
  (nextValue, previousValue) => {
    if (nextValue.trim() === previousValue?.trim()) return
    if (loading.value) return
    dingtalkConsumedCode.value = null
    dingtalkProcessingCode.value = null
    if (!cloudSession.value?.loggedIn) {
      resetDingtalkDiscovery()
      scheduleDingtalkDiscovery(false)
    }
  },
)

watch(loginTab, (value) => {
  if (value === 'dingtalk' && showDingtalkTabs.value) {
    nextTick(() => initDingtalkQr().catch(() => {}))
  }
})

watch(selectedDingtalkOrgId, async () => {
  if (ignoreNextOrgWatch) {
    ignoreNextOrgWatch = false
    return
  }
  if (!dingtalkOptions.value.length) return
  resetDingtalkQrState(true)
  await loadSelectedDingtalkConfig()
  if (loginTab.value === 'dingtalk' && showDingtalkTabs.value) {
    await nextTick()
    await initDingtalkQr()
  }
})

onMounted(() => {
  window.addEventListener('desktop:settings-updated', handleSettingsUpdated)
  load().catch(() => {})
})

onBeforeUnmount(() => {
  window.removeEventListener('desktop:settings-updated', handleSettingsUpdated)
  clearDingtalkDiscoveryTimer()
  clearDingtalkQrStaleTimer()
  clearDingtalkStatusPollTimer()
})
</script>

<template>
  <div class="desktop-login-page">
    <NSpin :show="loading" class="desktop-login-spin">
      <div class="desktop-login-shell">
        <section class="desktop-login-card desktop-panel-strong">
          <div class="desktop-login-card-inner">
            <div v-if="activeThemePreset === 'ciqtek'" class="desktop-login-brand-strip">
              <img :src="ciqtekThemeAssets.horizontalLogo" alt="CIQTEK" class="desktop-login-brand-logo" />
              <div class="desktop-login-brand-copyline">
                <div class="desktop-login-brand-kicker">Precision Theme</div>
                <div class="desktop-login-brand-copy">国仪量子主题已启用，界面会切换为实验室级精密蓝风格。</div>
              </div>
            </div>
            <div class="desktop-login-card-head">
              <div>
                <div class="desktop-kicker">Cloud Access</div>
                <div class="desktop-login-card-title">云端登录</div>
                <div class="desktop-login-card-copy">
                  账号密码登录与钉钉扫码登录共用同一套云端会话。
                </div>
              </div>
              <div class="desktop-login-tag-group">
                <NTag v-if="showDingtalkTabs" type="success" :bordered="false" size="small">
                  DingTalk Ready
                </NTag>
                <NTag :type="cloudSession?.loggedIn ? 'success' : 'warning'" :bordered="false" size="small">
                  {{ cloudSession?.loggedIn ? '已连接' : '待登录' }}
                </NTag>
              </div>
            </div>

            <template v-if="cloudSession?.loggedIn">
              <div class="desktop-login-status">
                <div class="text-sm font-semibold text-slate-900">{{ accountName }}</div>
                <div class="mt-1 text-xs text-[var(--desktop-muted)]">
                  {{ cloudSession.user?.type || 'normal' }}
                  <span v-if="cloudSession.user?.org_id"> · org {{ cloudSession.user.org_id }}</span>
                </div>
                <div
                  class="mt-3 break-all text-xs text-[var(--desktop-soft)]"
                >
                  {{ cloudSession.serverUrl }}
                </div>
              </div>

              <div class="desktop-login-actions">
                <NButton type="primary" strong class="desktop-elevated-button" @click="router.push(redirectTarget)">
                  {{ primaryActionLabel }}
                </NButton>
                <NButton secondary strong @click="router.push('/desktop/settings')">查看设置</NButton>
                <NButton tertiary :loading="loggingOut" @click="logout">退出登录</NButton>
              </div>
            </template>

            <template v-else>
              <NTabs v-if="showDingtalkTabs" v-model:value="loginTab" type="line" animated>
                <NTabPane name="password" tab="账号密码">
                  <NForm label-placement="top" class="desktop-login-form">
                    <NFormItem label="用户名">
                      <NInput
                        v-model:value="form.username"
                        placeholder="输入登录用户名"
                        @keydown.enter.prevent="submitPasswordLogin"
                      />
                    </NFormItem>
                    <NFormItem label="密码">
                      <NInput
                        v-model:value="form.password"
                        type="password"
                        show-password-on="click"
                        placeholder="输入登录密码"
                        @keydown.enter.prevent="submitPasswordLogin"
                      />
                    </NFormItem>
                    <div class="desktop-login-actions">
                      <NButton type="primary" strong class="desktop-elevated-button" :loading="submitting" @click="submitPasswordLogin">
                        登录云端
                      </NButton>
                      <NButton secondary @click="router.push('/desktop/settings')">查看设置</NButton>
                    </div>
                  </NForm>
                </NTabPane>

                <NTabPane name="dingtalk" tab="钉钉扫码">
                  <NSpin :show="dingtalkLoading || dingtalkDiscoveryLoading || dingtalkConfigLoading" description="登录中...">
                    <div class="desktop-dingtalk-pane">
                      <NSelect
                        v-if="dingtalkOptions.length > 0"
                        v-model:value="selectedDingtalkOrgId"
                        :options="dingtalkOrgSelectOptions"
                        placeholder="选择要登录的组织"
                      />


                      <NAlert v-if="needsOrgSelection" type="info" :show-icon="false">
                        当前存在多个启用钉钉登录的组织，请先选择目标组织。
                      </NAlert>
                      <NAlert v-else-if="dingtalkQrExpired" type="warning">
                        当前二维码已过期，请点击下方按钮重新生成。
                      </NAlert>
                      <NAlert v-else-if="dingtalkQrErrorMessage" type="error">
                        {{ dingtalkQrErrorMessage }}
                      </NAlert>
                      <NAlert v-else-if="dingtalkStatusMessage" type="info">
                        {{ dingtalkStatusMessage }}
                      </NAlert>
                      <NAlert v-else-if="dingtalkQrStale" type="info">
                        二维码已显示较久。如扫码无响应，请手动刷新后再试。
                      </NAlert>

                      <div
                        v-if="usesLegacyDingtalkQr"
                        id="dingtalk-qr-container"
                        class="desktop-dingtalk-qr-container"
                      />
                      <div v-else class="desktop-dingtalk-browser-card">
                        <div class="desktop-dingtalk-browser-title">系统浏览器授权</div>
                        <p class="desktop-dingtalk-hint">
                          {{ needsOrgSelection ? '选择组织后即可打开浏览器继续登录。' : '将使用系统默认浏览器打开钉钉授权页，确认后桌面端会自动继续登录。' }}
                        </p>
                      </div>
                      <p v-if="usesLegacyDingtalkQr" class="desktop-dingtalk-hint">
                        {{ needsOrgSelection ? '选择组织后会显示对应二维码' : '请使用钉钉 App 扫码，并在浏览器中确认授权' }}
                      </p>
                      <div class="desktop-dingtalk-actions">
                        <NButton
                          v-if="!usesLegacyDingtalkQr"
                          type="primary"
                          strong
                          :disabled="needsOrgSelection"
                          :loading="dingtalkLoading || dingtalkDiscoveryLoading || dingtalkConfigLoading"
                          @click="reopenDingtalkBrowser"
                        >
                          {{ dingtalkDesktopLogin?.authUrl ? '重新打开浏览器' : '打开浏览器登录' }}
                        </NButton>
                        <NButton
                          v-if="!usesLegacyDingtalkQr"
                          secondary
                          :disabled="needsOrgSelection"
                          :loading="dingtalkLoading || dingtalkDiscoveryLoading || dingtalkConfigLoading"
                          @click="refreshDingtalkQr"
                        >
                          刷新登录
                        </NButton>
                        <NButton
                          v-if="usesLegacyDingtalkQr"
                          secondary
                          :disabled="needsOrgSelection"
                          :loading="dingtalkLoading || dingtalkDiscoveryLoading || dingtalkConfigLoading"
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
                <div class="desktop-login-inline-note">
                  当前服务未检测到钉钉 SSO，继续使用账号密码登录。
                </div>
                <NForm label-placement="top" class="desktop-login-form">
                  <NFormItem label="用户名">
                    <NInput
                      v-model:value="form.username"
                      placeholder="输入登录用户名"
                      @keydown.enter.prevent="submitPasswordLogin"
                    />
                  </NFormItem>
                  <NFormItem label="密码">
                    <NInput
                      v-model:value="form.password"
                      type="password"
                      show-password-on="click"
                      placeholder="输入登录密码"
                      @keydown.enter.prevent="submitPasswordLogin"
                    />
                  </NFormItem>
                  <div class="desktop-login-actions">
                    <NButton type="primary" strong class="desktop-elevated-button" :loading="submitting" @click="submitPasswordLogin">
                      登录云端
                    </NButton>
                    <NButton secondary @click="router.push('/desktop/settings')">查看设置</NButton>
                  </div>
                </NForm>
              </template>

              <div class="desktop-login-server-inline">
                <span class="desktop-login-server-value">{{ serverUrlSummary }}</span>
                <NPopover
                  v-model:show="serverConfigExpanded"
                  trigger="click"
                  placement="top-end"
                  :show-arrow="false"
                  style="max-width: 360px"
                >
                  <template #trigger>
                    <button type="button" class="desktop-login-server-trigger">配置</button>
                  </template>

                  <div class="desktop-login-server-popover">
                    <div class="desktop-login-server-popover-summary">
                      当前地址：{{ serverUrlSummary }}
                    </div>
                    <NForm label-placement="top" class="desktop-login-form">
                      <NFormItem label="预设地址">
                        <NSelect
                          :value="selectedServerOption"
                          :options="serverOptionItems"
                          @update:value="applyServerOption"
                        />
                      </NFormItem>
                      <NFormItem label="自定义服务地址">
                        <NInput
                          v-model:value="form.serverUrl"
                          placeholder="127.0.0.1:8000 或 https://soul.example.com"
                        />
                      </NFormItem>
                      <div class="desktop-login-server-popover-actions">
                        <NButton
                          type="primary"
                          strong
                          size="small"
                          :loading="savingServerUrl"
                          @click="saveServerUrlPreference({ announce: true, collapse: true })"
                        >
                          应用
                        </NButton>
                        <NButton tertiary size="small" @click="resetServerUrlToDefault">
                          恢复默认
                        </NButton>
                      </div>
                    </NForm>
                    <div v-if="!form.serverUrl.trim()" class="desktop-login-note">
                      填写服务地址后，桌面端会自动探测该服务是否启用了钉钉扫码登录。
                    </div>
                  </div>
                </NPopover>
              </div>
            </template>
          </div>
        </section>
      </div>
    </NSpin>
  </div>
</template>

<style scoped>
.desktop-login-page {
  position: relative;
  display: flex;
  width: 100%;
  min-width: 0;
  min-height: 0;
  height: 100%;
  padding: 24px;
  overflow: hidden;
  isolation: isolate;
}






.desktop-login-spin,
.desktop-login-shell {
  position: relative;
  z-index: 1;
}

.desktop-login-spin {
  display: flex;
  flex: 1 1 auto;
  width: 100%;
  min-width: 0;
  min-height: 0;
}

.desktop-login-spin :deep(.n-spin-container) {
  display: flex;
  flex: 1 1 auto;
  width: 100%;
  min-width: 0;
  min-height: 0;
}

.desktop-login-spin :deep(.n-spin-content) {
  width: 100%;
  min-width: 0;
}

.desktop-login-shell {
  display: flex;
  flex: 1 1 auto;
  width: 100%;
  height: 100%;
  min-height: 0;
  align-items: center;
  justify-content: center;
}

.desktop-login-card {
  position: relative;
  display: flex;
  flex: 0 1 580px;
  width: min(580px, 100%);
  min-width: 0;
  min-height: 0;
  max-height: 100%;
  padding: 32px;
  align-items: center;
  justify-content: center;
  overflow: auto;
  border: 1px solid rgba(255, 255, 255, 0.22);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.78), rgba(255, 255, 255, 0.68));
  box-shadow:
    0 26px 72px rgba(15, 23, 42, 0.28),
    inset 0 1px 0 rgba(255, 255, 255, 0.38);
  backdrop-filter: blur(24px) saturate(1.08);
}



.desktop-login-card-inner {
  position: relative;
  z-index: 1;
  display: flex;
  width: 100%;
  min-width: 0;
  max-width: 100%;
  flex-direction: column;
  gap: 20px;
}

.desktop-login-brand-strip {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  padding: 14px 16px;
  border: 1px solid color-mix(in srgb, var(--desktop-brand) 16%, var(--desktop-border));
  border-radius: 20px;
  background: linear-gradient(135deg, color-mix(in srgb, var(--desktop-brand) 6%, white 94%), rgba(255, 255, 255, 0.82));
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.44);
}

.desktop-login-brand-logo {
  max-width: min(240px, 46%);
  max-height: 34px;
  object-fit: contain;
}

.desktop-login-brand-copyline {
  min-width: 0;
  text-align: right;
}

.desktop-login-brand-kicker {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-brand-strong);
}

.desktop-login-brand-copy {
  margin-top: 6px;
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.7;
}

.desktop-login-note,
.desktop-login-card-copy {
  color: rgba(15, 23, 42, 0.72);
  line-height: 1.8;
}

.desktop-login-card-title {
  color: #0f172a;
  margin-top: 8px;
  font-size: 24px;
  font-weight: 600;
  letter-spacing: -0.04em;
}

.desktop-login-card-head,
.desktop-login-tag-group,
.desktop-login-actions {
  display: flex;
  gap: 12px;
}

.desktop-login-card-head {
  align-items: flex-start;
  justify-content: space-between;
}

.desktop-login-tag-group,
.desktop-login-actions {
  flex-wrap: wrap;
}

.desktop-login-status {
  border: 1px solid color-mix(in srgb, var(--desktop-brand) 18%, transparent);
  border-radius: 20px;
  background: linear-gradient(180deg, color-mix(in srgb, var(--desktop-brand) 8%, white 92%), rgba(255, 255, 255, 0.64));
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.45);
  padding: 18px;
}

.desktop-login-form {
  display: flex;
  flex-direction: column;
}

.desktop-login-server-inline {
  display: flex;
  align-items: center;
  gap: 10px;
  justify-content: flex-end;
  font-size: 12px;
  line-height: 1.6;
  margin-top: -4px;
}

.desktop-login-server-value {
  max-width: min(320px, 55vw);
  overflow: hidden;
  color: rgba(15, 23, 42, 0.52);
  text-overflow: ellipsis;
  white-space: nowrap;
}

.desktop-login-server-value:hover {
  color: rgba(15, 23, 42, 0.72);
}

.desktop-login-server-trigger,
.desktop-login-server-value {
  font-size: 12px;
}

.desktop-login-server-trigger {
  flex: none;
  appearance: none;
  border: 0;
  background: transparent;
  padding: 0;
  color: var(--desktop-brand-strong);
  font: inherit;
  font-weight: 600;
  line-height: inherit;
  cursor: pointer;
}

.desktop-login-server-trigger:hover {
  color: var(--desktop-brand);
}

.desktop-login-server-popover {
  display: flex;
  min-width: min(320px, calc(100vw - 64px));
  flex-direction: column;
  gap: 12px;
}

.desktop-login-server-popover-summary {
  color: rgba(15, 23, 42, 0.56);
  font-size: 12px;
  line-height: 1.7;
  word-break: break-all;
}

.desktop-login-server-popover-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
}

.desktop-login-inline-note {
  border: 1px solid rgba(255, 255, 255, 0.26);
  border-radius: 16px;
  background: rgba(248, 250, 252, 0.42);
  color: rgba(15, 23, 42, 0.68);
  font-size: 12px;
  line-height: 1.7;
  padding: 12px 14px;
  backdrop-filter: blur(14px);
}

.desktop-dingtalk-pane {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.desktop-dingtalk-qr-container {
  min-height: 320px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 20px;
  border: 1px solid rgba(255, 255, 255, 0.26);
  background: rgba(255, 255, 255, 0.54);
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.58),
    0 14px 32px rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(18px);
}

.desktop-dingtalk-browser-card {
  display: flex;
  min-height: 220px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  border-radius: 20px;
  border: 1px solid rgba(255, 255, 255, 0.26);
  background: linear-gradient(180deg, rgba(248, 250, 252, 0.62), rgba(255, 255, 255, 0.5));
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.6),
    0 14px 32px rgba(15, 23, 42, 0.08);
  backdrop-filter: blur(18px);
  padding: 28px 24px;
}

.desktop-dingtalk-browser-title {
  color: #0f172a;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.02em;
}

.desktop-dingtalk-hint {
  margin: 0;
  text-align: center;
  color: rgba(51, 65, 85, 0.86);
  font-size: 13px;
}

.desktop-dingtalk-actions {
  display: flex;
  justify-content: center;
}




:global(:root[data-desktop-theme='dark']) .desktop-login-card {
  border-color: rgba(148, 163, 184, 0.18);
  background: linear-gradient(180deg, rgba(9, 14, 24, 0.8), rgba(9, 14, 24, 0.72));
  box-shadow:
    0 28px 72px rgba(2, 6, 23, 0.44),
    inset 0 1px 0 rgba(255, 255, 255, 0.04);
}

:global(:root[data-desktop-theme-preset='ciqtek']) .desktop-login-card {
  border-color: color-mix(in srgb, var(--desktop-brand) 16%, rgba(255, 255, 255, 0.46));
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.84), rgba(244, 248, 252, 0.78));
}

:global(:root[data-desktop-theme='dark'][data-desktop-theme-preset='ciqtek']) .desktop-login-card {
  border-color: rgba(104, 172, 231, 0.18);
  background: linear-gradient(180deg, rgba(8, 18, 29, 0.84), rgba(9, 20, 32, 0.76));
}



:global(:root[data-desktop-theme='dark']) .desktop-login-card-title {
  color: var(--desktop-text);
}

:global(:root[data-desktop-theme='dark']) .desktop-login-note,
:global(:root[data-desktop-theme='dark']) .desktop-login-card-copy,
:global(:root[data-desktop-theme='dark']) .desktop-login-inline-note,
:global(:root[data-desktop-theme='dark']) .desktop-dingtalk-hint {
  color: rgba(226, 232, 240, 0.76);
}

:global(:root[data-desktop-theme='dark']) .desktop-login-inline-note,
:global(:root[data-desktop-theme='dark']) .desktop-dingtalk-qr-container,
:global(:root[data-desktop-theme='dark']) .desktop-dingtalk-browser-card {
  border-color: rgba(148, 163, 184, 0.16);
  background: rgba(15, 23, 42, 0.42);
}

:global(:root[data-desktop-theme='dark']) .desktop-login-server-value,
:global(:root[data-desktop-theme='dark']) .desktop-login-server-popover-summary {
  color: rgba(226, 232, 240, 0.68);
}

:global(:root[data-desktop-theme='dark']) .desktop-login-server-trigger {
  color: color-mix(in srgb, var(--desktop-brand) 72%, white 28%);
}

:global(:root[data-desktop-theme='dark']) .desktop-login-status {
  border-color: color-mix(in srgb, var(--desktop-brand) 22%, transparent);
  background: linear-gradient(180deg, color-mix(in srgb, var(--desktop-brand) 16%, rgba(15, 23, 42, 0.84)), rgba(15, 23, 42, 0.22));
}

:global(:root[data-desktop-theme='dark'][data-desktop-theme-preset='ciqtek']) .desktop-login-brand-strip {
  background: linear-gradient(135deg, rgba(12, 24, 38, 0.94), rgba(9, 20, 32, 0.84));
}

:global(:root[data-desktop-theme='dark']) .desktop-dingtalk-browser-title {
  color: var(--desktop-text);
}

@media (max-width: 960px) {
  .desktop-login-page {
    padding: 16px;
  }

  .desktop-login-shell {
    justify-content: center;
  }

  .desktop-login-card {
    padding: 24px;
  }
}
</style>
