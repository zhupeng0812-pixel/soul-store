<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NForm, NFormItem, NInput, NSpin, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopCloudSession } from '../types'

const router = useRouter()
const route = useRoute()
const message = useMessage()
const defaultServerUrl = (import.meta.env.VITE_DESKTOP_DEFAULT_SERVER_URL as string | undefined)?.trim() || ''

const loading = ref(true)
const submitting = ref(false)
const loggingOut = ref(false)
const cloudSession = ref<DesktopCloudSession | null>(null)
const form = reactive({
  serverUrl: defaultServerUrl,
  username: '',
  password: '',
})

const featureList = [
  {
    label: 'Remote Shell',
    copy: '登录后可直接拉取云端工作区、会话列表与实例状态。',
  },
  {
    label: 'Skills Sync',
    copy: '为实例安装技能前，先建立统一账号上下文，减少重复配置。',
  },
  {
    label: 'Shared Session',
    copy: '桌面端沿用与 Web 端一致的服务端登录链路，便于协同切换。',
  },
]

const redirectTarget = computed(() => {
  const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
  return redirect.startsWith('/desktop') ? redirect : '/desktop/workspaces'
})

const primaryActionLabel = computed(() =>
  redirectTarget.value === '/desktop/workspaces' ? '进入工作区' : '继续之前的操作',
)

const accountName = computed(
  () => cloudSession.value?.user?.display_name || cloudSession.value?.user?.username || '已连接账号',
)

async function load() {
  loading.value = true
  try {
    const [session, settings] = await Promise.all([
      desktopApi.cloud.getSession(),
      desktopApi.settings.get(),
    ])
    cloudSession.value = session
    form.serverUrl = session.serverUrl || settings.account?.serverUrl || defaultServerUrl || form.serverUrl
    form.username = session.user?.username || form.username
  } catch (error) {
    message.error(error instanceof Error ? error.message : '加载云端登录状态失败')
  } finally {
    loading.value = false
  }
}

async function submit() {
  if (!form.serverUrl.trim() || !form.username.trim() || !form.password.trim()) {
    message.warning('请完整填写服务地址、用户名和密码')
    return
  }

  submitting.value = true
  try {
    cloudSession.value = await desktopApi.cloud.login({
      serverUrl: form.serverUrl.trim(),
      username: form.username.trim(),
      password: form.password,
    })
    form.password = ''
    message.success('云端登录成功')
    router.replace(redirectTarget.value)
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
    message.success('已退出当前云端账号')
  } catch (error) {
    message.error(error instanceof Error ? error.message : '退出登录失败')
  } finally {
    loggingOut.value = false
  }
}

function continueToTarget() {
  router.push(redirectTarget.value)
}

function openSettings() {
  router.push('/desktop/settings')
}

onMounted(() => {
  load().catch(() => {})
})
</script>

<template>
  <div class="desktop-login-page">
    <NSpin :show="loading" class="desktop-login-spin">
      <div class="desktop-login-shell">
        <section class="desktop-login-copy desktop-panel">
          <div class="desktop-login-orbit desktop-login-orbit-a" />
          <div class="desktop-login-orbit desktop-login-orbit-b" />

          <div class="relative z-[1]">
            <div class="desktop-login-badge">
              SoulStore Cloud
            </div>
            <h1 class="desktop-login-title">
              在桌面端接入与 Web 一致的云端登录入口。
            </h1>
            <p class="desktop-login-summary">
              登录后即可在 Electron 中访问远端 Shell、实例技能和云端会话。视觉层级延续
              web 登录页的中心卡片结构，但保持 desktop 当前的玻璃化质感和工作台语义。
            </p>
            <div class="desktop-login-server">
              <span class="desktop-login-server-label">当前目标</span>
              <span class="desktop-login-server-value">
                {{ form.serverUrl || '填写你的 SoulStore 服务地址' }}
              </span>
            </div>
          </div>

          <div class="relative z-[1] grid gap-3">
            <article
              v-for="feature in featureList"
              :key="feature.label"
              class="desktop-login-feature"
            >
              <div class="desktop-login-feature-label">{{ feature.label }}</div>
              <div class="desktop-login-feature-copy">{{ feature.copy }}</div>
            </article>
          </div>
        </section>

        <section class="desktop-login-card desktop-panel-strong">
          <div class="desktop-login-card-head">
            <div>
              <div class="desktop-kicker">Cloud Access</div>
              <div class="mt-2 text-[24px] font-semibold tracking-[-0.04em] text-slate-900">
                云端登录
              </div>
              <div class="mt-2 text-sm leading-7 text-[var(--desktop-muted)]">
                使用与 web 端同一套用户名密码接口，完成桌面端云端会话接入。
              </div>
            </div>
            <NTag
              :type="cloudSession?.loggedIn ? 'success' : 'warning'"
              :bordered="false"
              size="small"
            >
              {{ cloudSession?.loggedIn ? '已连接' : '待登录' }}
            </NTag>
          </div>

          <template v-if="cloudSession?.loggedIn">
            <div class="desktop-login-status">
              <div>
                <div class="text-sm font-semibold text-slate-900">
                  {{ accountName }}
                </div>
                <div class="mt-1 text-xs text-[var(--desktop-muted)]">
                  {{ cloudSession.user?.type || 'normal' }}
                  <span v-if="cloudSession.user?.org_id">
                    · org {{ cloudSession.user.org_id }}
                  </span>
                </div>
              </div>
              <div class="mt-3 break-all text-xs text-[var(--desktop-soft)]">
                {{ cloudSession.serverUrl }}
              </div>
            </div>

            <div class="desktop-login-actions">
              <NButton
                type="primary"
                strong
                class="desktop-elevated-button"
                @click="continueToTarget"
              >
                {{ primaryActionLabel }}
              </NButton>
              <NButton secondary strong @click="openSettings">打开设置</NButton>
              <NButton tertiary :loading="loggingOut" @click="logout">退出登录</NButton>
            </div>
          </template>

          <NForm v-else label-placement="top" class="desktop-login-form">
            <NFormItem label="服务地址">
              <NInput
                v-model:value="form.serverUrl"
                placeholder="127.0.0.1:8000 或 https://soul.example.com"
              />
            </NFormItem>
            <NFormItem label="用户名">
              <NInput
                v-model:value="form.username"
                placeholder="输入登录用户名"
                @keydown.enter.prevent="submit"
              />
            </NFormItem>
            <NFormItem label="密码">
              <NInput
                v-model:value="form.password"
                type="password"
                show-password-on="click"
                placeholder="输入登录密码"
                @keydown.enter.prevent="submit"
              />
            </NFormItem>

            <div class="desktop-login-actions">
              <NButton
                type="primary"
                strong
                class="desktop-elevated-button"
                :loading="submitting"
                @click="submit"
              >
                登录云端
              </NButton>
              <NButton secondary @click="openSettings">查看设置</NButton>
            </div>

            <div class="desktop-login-note">
              支持直接输入 127.0.0.1:8000 这类地址，桌面端会自动补齐协议并在登录成功后回跳。
            </div>
          </NForm>
        </section>
      </div>
    </NSpin>
  </div>
</template>

<style scoped>
.desktop-login-page {
  min-height: 100%;
  padding: 24px;
}

.desktop-login-spin,
.desktop-login-spin :deep(.n-spin-container) {
  min-height: 100%;
}

.desktop-login-shell {
  display: grid;
  min-height: 100%;
  grid-template-columns: minmax(0, 1.1fr) minmax(360px, 440px);
  gap: 24px;
}

.desktop-login-copy,
.desktop-login-card {
  min-height: 100%;
}

.desktop-login-copy {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
  gap: 24px;
  overflow: hidden;
  padding: 32px;
  background:
    linear-gradient(135deg, rgba(24, 160, 88, 0.12), rgba(59, 130, 246, 0.06)),
    linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(255, 255, 255, 0.88));
}

.desktop-login-card {
  display: flex;
  flex-direction: column;
  justify-content: center;
  gap: 24px;
  padding: 32px;
}

.desktop-login-orbit {
  position: absolute;
  border-radius: 999px;
  filter: blur(2px);
}

.desktop-login-orbit-a {
  right: -72px;
  top: -48px;
  height: 220px;
  width: 220px;
  background: radial-gradient(circle, rgba(24, 160, 88, 0.18), transparent 68%);
}

.desktop-login-orbit-b {
  bottom: -96px;
  left: -24px;
  height: 260px;
  width: 260px;
  background: radial-gradient(circle, rgba(59, 130, 246, 0.12), transparent 70%);
}

.desktop-login-badge {
  display: inline-flex;
  align-items: center;
  border: 1px solid rgba(24, 160, 88, 0.16);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.74);
  color: var(--desktop-brand-strong);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.22em;
  padding: 9px 14px;
  text-transform: uppercase;
}

.desktop-login-title {
  margin: 18px 0 0;
  max-width: 12ch;
  font-size: clamp(34px, 5vw, 54px);
  line-height: 1;
  letter-spacing: -0.06em;
  color: #0f172a;
}

.desktop-login-summary {
  margin: 18px 0 0;
  max-width: 620px;
  color: var(--desktop-muted);
  font-size: 15px;
  line-height: 1.9;
}

.desktop-login-server {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  margin-top: 22px;
  border: 1px solid rgba(15, 23, 42, 0.08);
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.7);
  padding: 12px 16px;
}

.desktop-login-server-label {
  color: var(--desktop-soft);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.desktop-login-server-value {
  color: #0f172a;
  font-size: 13px;
  font-weight: 600;
}

.desktop-login-feature {
  border: 1px solid rgba(15, 23, 42, 0.06);
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.72);
  padding: 16px 18px;
}

.desktop-login-feature-label {
  color: #0f172a;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.desktop-login-feature-copy {
  margin-top: 8px;
  color: var(--desktop-muted);
  font-size: 13px;
  line-height: 1.8;
}

.desktop-login-card-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.desktop-login-status {
  border: 1px solid rgba(24, 160, 88, 0.14);
  border-radius: 20px;
  background: linear-gradient(180deg, rgba(24, 160, 88, 0.08), rgba(255, 255, 255, 0.92));
  padding: 18px;
}

.desktop-login-form {
  display: flex;
  flex-direction: column;
}

.desktop-login-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
}

.desktop-login-note {
  color: var(--desktop-soft);
  font-size: 12px;
  line-height: 1.7;
}

@media (max-width: 960px) {
  .desktop-login-page {
    padding: 16px;
  }

  .desktop-login-shell {
    grid-template-columns: 1fr;
  }

  .desktop-login-copy,
  .desktop-login-card {
    padding: 24px;
  }

  .desktop-login-title {
    max-width: none;
  }
}
</style>
