<script setup lang="ts">
import { ref, watch, nextTick, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { NForm, NFormItem, NInput, NButton, NCard, NTabs, NTabPane, NSpin, useMessage } from 'naive-ui'
import { useAuthStore } from '../../stores/auth'
import { getDingtalkConfig } from '../../api/auth'
import type { DingtalkConfig } from '../../types'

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
const dingtalkLoading = ref(false)

onMounted(async () => {
  try {
    dingtalkConfig.value = await getDingtalkConfig()
  } catch {
    // 获取配置失败，隐藏钉钉 tab
  }
})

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

function initDingtalkQR() {
  if (!dingtalkConfig.value?.enabled) return
  if (typeof window.DTFrameLogin !== 'function') {
    message.error('钉钉登录 SDK 加载失败')
    return
  }

  window.DTFrameLogin(
    { id: 'dingtalk-qr-container', width: 300, height: 300 },
    {
      redirect_uri: encodeURIComponent(dingtalkConfig.value.redirect_uri),
      client_id: dingtalkConfig.value.app_key,
      scope: 'openid',
      response_type: 'code',
      state: 'soulstore',
      prompt: 'consent',
    },
    async (loginResult) => {
      dingtalkLoading.value = true
      try {
        await auth.loginWithDingtalk(loginResult.authCode)
        message.success('登录成功')
        const redirect = (route.query.redirect as string) || '/'
        router.replace(redirect)
      } catch (e: unknown) {
        const err = e as { response?: { data?: { detail?: string } } }
        const msg = err.response?.data?.detail ?? '钉钉登录失败'
        message.error(String(msg))
      } finally {
        dingtalkLoading.value = false
      }
    },
    (errorMsg) => {
      message.error('钉钉登录失败: ' + errorMsg)
    },
  )
}

watch(loginTab, (val) => {
  if (val === 'dingtalk') {
    nextTick(() => initDingtalkQR())
  }
})
</script>

<template>
  <div class="flex min-h-screen items-center justify-center bg-gray-100">
    <NCard class="w-full max-w-md" title="SoulStore 登录">
      <NTabs
        v-if="dingtalkConfig?.enabled"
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
          <NSpin :show="dingtalkLoading" description="登录中...">
            <div id="dingtalk-qr-container" class="flex justify-center py-4" style="min-height: 320px;" />
            <p class="text-center text-gray-400 text-sm">
              请使用钉钉 App 扫描二维码登录
            </p>
          </NSpin>
        </NTabPane>
      </NTabs>

      <!-- 未启用钉钉时显示纯密码表单 -->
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
    </NCard>
  </div>
</template>
