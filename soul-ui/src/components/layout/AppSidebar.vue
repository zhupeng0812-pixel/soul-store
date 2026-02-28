<script setup lang="ts">
import { NMenu } from 'naive-ui'
import { useRouter, useRoute } from 'vue-router'
import { computed } from 'vue'
import { useAuthStore } from '../../stores/auth'
import {
  canAccessSouls,
  canAccessTemplates,
  canAccessShells,
  canAccessSettings,
} from '../../utils/permission'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()

const menuOptions = computed(() => {
  const items: Array<{ label: string; key: string; path?: string; children?: Array<{ label: string; key: string; path: string }> }> = []
  items.push({ label: '总览', key: 'dashboard', path: '/' })
  if (canAccessSouls(auth.user)) {
    items.push({
      label: '灵魂',
      key: 'souls',
      path: '/souls',
      children: [
        { label: '灵魂列表', key: 'souls-list', path: '/souls' },
        { label: '创建灵魂', key: 'souls-create', path: '/souls/create' },
      ],
    })
  }
  if (canAccessTemplates(auth.user)) {
    items.push({
      label: '模板',
      key: 'templates',
      path: '/templates',
      children: [{ label: '模板列表', key: 'templates-list', path: '/templates' }],
    })
  }
  if (canAccessShells(auth.user)) {
    items.push({
      label: '壳',
      key: 'shells',
      path: '/shells',
      children: [{ label: '壳列表', key: 'shells-list', path: '/shells' }],
    })
  }
  if (canAccessSettings(auth.user)) {
    items.push({
      label: '设置',
      key: 'settings',
      path: '/settings/users',
      children: [
        { label: '用户', key: 'users', path: '/settings/users' },
        { label: '组织', key: 'orgs', path: '/settings/orgs' },
        { label: '角色', key: 'roles', path: '/settings/roles' },
        { label: 'API Key', key: 'apikeys', path: '/settings/apikeys' },
      ],
    })
  }
  return items
})

const keyToPath: Record<string, string> = {
  dashboard: '/',
  'souls-list': '/souls',
  'souls-create': '/souls/create',
  'templates-list': '/templates',
  'shells-list': '/shells',
  users: '/settings/users',
  orgs: '/settings/orgs',
  roles: '/settings/roles',
  apikeys: '/settings/apikeys',
}

const activeKey = computed(() => {
  const path = route.path
  if (path === '/') return 'dashboard'
  if (path.startsWith('/souls/create')) return 'souls-create'
  if (path.startsWith('/souls')) return path === '/souls' ? 'souls-list' : 'souls'
  if (path.startsWith('/templates')) return path === '/templates' ? 'templates-list' : 'templates'
  if (path.startsWith('/shells')) return path === '/shells' ? 'shells-list' : 'shells'
  if (path.startsWith('/settings/users')) return 'users'
  if (path.startsWith('/settings/orgs')) return 'orgs'
  if (path.startsWith('/settings/roles')) return 'roles'
  if (path.startsWith('/settings/apikeys')) return 'apikeys'
  return 'dashboard'
})

function handleUpdateValue(key: string) {
  const path = keyToPath[key]
  if (path) router.push(path)
}
</script>

<template>
  <aside class="w-56 shrink-0 border-r border-gray-200 bg-white">
    <NMenu
      :value="activeKey"
      :options="menuOptions"
      :expand-icon="undefined"
      style="height: 100%"
      @update:value="handleUpdateValue"
    />
  </aside>
</template>
