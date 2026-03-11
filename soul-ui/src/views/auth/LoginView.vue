<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NAlert, NButton, NCard, NForm, NFormItem, NInput, NSelect, NSpin, NTabPane, NTabs, NTag, useMessage } from 'naive-ui'
import { useAuthStore } from '../../stores/auth'
import { getDingtalkConfig, getDingtalkLoginOptions } from '../../api/auth'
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

const DINGTALK_QR_STALE_HINT_MS = 90_000
let dingtalkQrStaleTimer: number | null = null
let dingtalkQrGeneration = 0

const hasOrgScopedDingtalk = computed(() => dingtalkOptions.value.length > 0)
const dingtalkEnabled = computed(() => hasOrgScopedDingtalk.value || Boolean(dingtalkConfig.value?.enabled))
const availableOrgCountLabel = computed(() => `${dingtalkOptions.value.length} 个组织可用`)
const dingtalkOrgSelectOptions = computed(() =>
  dingtalkOptions.value.map((item) => ({ label: item.org_name, value: item.org_id })),
)
const needsOrgSelection = computed(() => hasOrgScopedDingtalk.value && !selectedDingtalkOrgId.value)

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

function parseDingtalkState(raw: unknown): { orgId: string | null; redirect: string } | null {
  if (typeof raw !== 'string' || !raw.startsWith('soulstore:')) return null
  try {
    const decoded = JSON.parse(decodeStateSegment(raw.slice('soulstore:'.length))) as {
      orgId?: string | null
      redirect?: string
    }
    return {
      orgId: decoded.orgId || null,
      redirect: decoded.redirect || '/',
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
  const targetOrgId =
    parsedState?.orgId ||
    (typeof route.query.org_id === 'string' ? route.query.org_id : null) ||
    selectedDingtalkOrgId.value

  if (targetOrgId) {
    selectedDingtalkOrgId.value = targetOrgId
  }

  dingtalkLoading.value = true
  return completeDingtalkLogin(authCode, targetOrgId, parsedState?.redirect || '/')
}

onMounted(async () => {
  try {
    const callbackHandled = await handleDingtalkCallback()
    if (callbackHandled) return

    const options = await getDingtalkLoginOptions()
    dingtalkOptions.value = options.organizations || []
    if (typeof route.query.org_id === 'string') {
      const matchedOrg = dingtalkOptions.value.find((item) => item.org_id === route.query.org_id)
      if (matchedOrg) {
        selectedDingtalkOrgId.value = matchedOrg.org_id
        await loadSelectedDingtalkConfig()
        return
      }
    }
    if (dingtalkOptions.value.length === 1) {
      const [firstOrg] = dingtalkOptions.value
      if (firstOrg) {
        selectedDingtalkOrgId.value = firstOrg.org_id
        await loadSelectedDingtalkConfig()
      }
    } else if (dingtalkOptions.value.length === 0) {
      dingtalkConfig.value = await getDingtalkConfig()
    } else {
      dingtalkConfig.value = null
    }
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
  if (dingtalkConsumedCode.value === authCode || dingtalkProcessingCode.value === authCode) {
    return false
  }

  dingtalkProcessingCode.value = authCode
  dingtalkLoading.value = true
  try {
    await auth.loginWithDingtalk(authCode, orgId)
    dingtalkConsumedCode.value = authCode
    resetDingtalkQrState()
    message.success('登录成功')
    await router.replace(redirect)
    return true
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    const msg = err.response?.data?.detail ?? '钉钉登录失败'
    if (typeof msg === 'string' && msg.includes('invalidParameter.authCode.notFound') && dingtalkConsumedCode.value === authCode) {
      return false
    }
    message.error(String(msg))
    const fallbackQuery: Record<string, string> = {}
    if (typeof route.query.redirect === 'string') fallbackQuery.redirect = route.query.redirect
    if (orgId) fallbackQuery.org_id = orgId
    if (route.path !== '/login' || Object.keys(route.query).length > 0) {
      await router.replace({ path: '/login', query: fallbackQuery })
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
      <section class="login-panel">
        <div class="login-panel__badge">SoulStore Enterprise Access</div>
        <h1 class="login-panel__title">统一账号登录与组织级钉钉接入</h1>
        <p class="login-panel__desc">
          新版登录页支持按组织选择钉钉应用配置。管理员完成组织配置和通讯录同步后，员工可直接扫码进入对应组织。
        </p>
        <div class="login-panel__actions">
          <NButton class="login-panel__primary-action" type="primary" secondary size="large" @click="goIntroduce">
            先看 SoulStore 项目介绍
          </NButton>
          <p class="login-panel__actions-note">
            第一次使用时，先了解平台定位、核心价值和客户端下载入口，再决定登录或申请开通。
          </p>
        </div>

        <div class="login-panel__cards">
          <div class="login-panel__card">
            <div class="login-panel__card-label">登录方式</div>
            <div class="login-panel__card-value">{{ dingtalkEnabled ? '账号密码 + 钉钉扫码' : '账号密码' }}</div>
            <div class="login-panel__card-desc">兼容本地账号，也支持组织级 SSO。</div>
          </div>
          <div class="login-panel__card">
            <div class="login-panel__card-label">钉钉组织</div>
            <div class="login-panel__card-value">{{ hasOrgScopedDingtalk ? availableOrgCountLabel : '暂未开放' }}</div>
            <div class="login-panel__card-desc">
              {{ hasOrgScopedDingtalk ? '先选择组织，再初始化对应的扫码登录入口。' : '当前环境未发现启用中的组织级钉钉配置。' }}
            </div>
          </div>
        </div>
      </section>

      <NCard class="login-card" title="SoulStore 登录">
        <template #header-extra>
          <NTag v-if="dingtalkEnabled" size="small" type="success" :bordered="false">DingTalk Ready</NTag>
        </template>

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
  max-width: 1120px;
  display: grid;
  grid-template-columns: minmax(0, 1.05fr) minmax(360px, 420px);
  gap: 24px;
  align-items: stretch;
}

.login-panel {
  border: 1px solid rgba(148, 163, 184, 0.22);
  border-radius: 28px;
  padding: 32px;
  background: rgba(255, 255, 255, 0.78);
  backdrop-filter: blur(8px);
  box-shadow: 0 24px 60px rgba(15, 23, 42, 0.08);
}

.login-panel__badge {
  display: inline-flex;
  align-items: center;
  border-radius: 9999px;
  padding: 6px 12px;
  background: rgba(14, 165, 233, 0.12);
  color: #0369a1;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.login-panel__title {
  margin-top: 18px;
  font-size: 34px;
  line-height: 1.15;
  font-weight: 700;
  color: #0f172a;
}

.login-panel__desc {
  margin-top: 16px;
  max-width: 54ch;
  font-size: 15px;
  line-height: 1.8;
  color: #475569;
}

.login-panel__actions {
  margin-top: 18px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
}

.login-panel__primary-action {
  min-width: 240px;
}

.login-panel__actions-note {
  margin: 0;
  max-width: 44ch;
  color: #64748b;
  font-size: 13px;
  line-height: 1.7;
}

.login-panel__cards {
  margin-top: 28px;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.login-panel__card {
  border-radius: 22px;
  border: 1px solid rgba(148, 163, 184, 0.18);
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.92), rgba(248, 250, 252, 0.88));
  padding: 18px;
}

.login-panel__card-label {
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  color: #64748b;
}

.login-panel__card-value {
  margin-top: 10px;
  font-size: 22px;
  font-weight: 700;
  color: #0f172a;
}

.login-panel__card-desc {
  margin-top: 10px;
  font-size: 14px;
  line-height: 1.7;
  color: #475569;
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

@media (max-width: 980px) {
  .login-grid {
    grid-template-columns: 1fr;
  }

  .login-panel {
    padding: 24px;
  }
}

@media (max-width: 640px) {
  .login-shell {
    padding: 16px;
  }

  .login-panel__title {
    font-size: 28px;
  }

  .login-panel__cards {
    grid-template-columns: 1fr;
  }

  .login-card__footer {
    flex-direction: column;
    align-items: stretch;
  }
}
</style>
