<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton, NDropdown, NAvatar } from 'naive-ui'
import { useAuthStore } from '../../stores/auth'
import { resolveAvatarUrl } from '../../api/client'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const pageTitle = computed(() => (route.meta.title as string) ?? 'SoulStore')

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
    router.push('/profile')
  }
}
</script>

<template>
  <header class="flex h-14 items-center justify-between border-b border-gray-200 bg-white px-6">
    <div class="flex items-center gap-4">
      <h1 class="text-xl font-semibold text-gray-800">{{ pageTitle }}</h1>
    </div>
    <div class="flex items-center gap-3">
      <NDropdown :options="options" trigger="click" @select="handleSelect">
        <NButton quaternary class="gap-1">
          <NAvatar round size="small" :src="resolveAvatarUrl(auth.user?.avatar)">
            <template v-if="!resolveAvatarUrl(auth.user?.avatar)">
              {{ (auth.displayName || 'U').slice(0, 1).toUpperCase() }}
            </template>
          </NAvatar>
          <span>{{ auth.displayName || '用户' }}</span>
        </NButton>
      </NDropdown>
    </div>
  </header>
</template>
