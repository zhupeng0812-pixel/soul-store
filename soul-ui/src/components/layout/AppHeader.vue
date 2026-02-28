<script setup lang="ts">
import { NButton, NDropdown, NAvatar } from 'naive-ui'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../../stores/auth'

const router = useRouter()
const auth = useAuthStore()

const options = [
  { label: '个人设置', key: 'profile' },
  { label: 'API Key', key: 'apikeys' },
  { type: 'divider' as const },
  { label: '退出登录', key: 'logout' },
]

function handleSelect(key: string) {
  if (key === 'logout') {
    auth.logout()
    router.push('/login')
  } else if (key === 'apikeys') {
    router.push('/settings/apikeys')
  } else if (key === 'profile') {
    router.push('/settings/apikeys')
  }
}
</script>

<template>
  <header class="flex h-14 items-center justify-between border-b border-gray-200 bg-white px-6">
    <div class="flex items-center gap-4">
      <router-link to="/" class="text-xl font-semibold text-gray-800">SoulStore</router-link>
    </div>
    <div class="flex items-center gap-3">
      <NDropdown :options="options" trigger="click" @select="handleSelect">
        <NButton quaternary class="gap-1">
          <NAvatar round size="small">
            {{ (auth.displayName || 'U').slice(0, 1).toUpperCase() }}
          </NAvatar>
          <span>{{ auth.displayName || '用户' }}</span>
        </NButton>
      </NDropdown>
    </div>
  </header>
</template>
