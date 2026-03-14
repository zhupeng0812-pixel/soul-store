<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NAvatar, NBreadcrumb, NBreadcrumbItem, NButton, NDropdown } from 'naive-ui'
import { useAuthStore } from '../../stores/auth'
import { resolveAvatarUrl } from '../../api/client'
import { isAdmin } from '../../utils/permission'
import { usePageBreadcrumbs, type BreadcrumbItem } from './pageHeader'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const pageBreadcrumbs = usePageBreadcrumbs()

const dynamicTitleRouteNames = new Set([
  'SoulDetail',
  'TemplateDetail',
  'ShellDetail',
  'EcsDetail',
  'OpenClawDetail',
  'SkillDetail',
  'Chat',
])

function buildFallbackBreadcrumbs(path: string, title: string, adminUser: boolean): BreadcrumbItem[] {
  if (!adminUser) {
    if (path === '/' || path === '/chat') return [{ label: '聊天' }]
    if (path.startsWith('/chat/')) return [{ label: '聊天' }]
    if (path === '/me' || path === '/profile') return [{ label: '个人中心' }]
    if (path.startsWith('/souls')) {
      if (path === '/souls/create') return [{ label: '个人中心', path: '/me' }, { label: '创建 Soul' }]
      return [{ label: '个人中心', path: '/me' }, { label: title }]
    }
    if (path.startsWith('/templates')) return [{ label: '个人中心', path: '/me' }, { label: title }]
    return [{ label: title }]
  }

  if (path === '/') return [{ label: '总览' }]

  if (path.startsWith('/souls')) {
    if (path === '/souls') return [{ label: '总览', path: '/' }, { label: '灵魂列表' }]
    return [{ label: '总览', path: '/' }, { label: '灵魂列表', path: '/souls' }, { label: title }]
  }

  if (path.startsWith('/templates')) {
    if (path === '/templates') return [{ label: '总览', path: '/' }, { label: '模板列表' }]
    return [{ label: '总览', path: '/' }, { label: '模板列表', path: '/templates' }, { label: title }]
  }

  if (path.startsWith('/shells')) {
    if (path === '/shells') return [{ label: '总览', path: '/' }, { label: '壳列表' }]
    return [{ label: '总览', path: '/' }, { label: '壳列表', path: '/shells' }, { label: title }]
  }

  if (path.startsWith('/ecs')) {
    if (path === '/ecs') return [{ label: '总览', path: '/' }, { label: 'ECS 资源池' }]
    return [{ label: '总览', path: '/' }, { label: 'ECS 资源池', path: '/ecs' }, { label: title }]
  }

  if (path.startsWith('/openclaw')) {
    if (path === '/openclaw') return [{ label: '总览', path: '/' }, { label: 'OpenClaw 实例' }]
    return [{ label: '总览', path: '/' }, { label: 'OpenClaw 实例', path: '/openclaw' }, { label: title }]
  }

  if (path.startsWith('/chat')) {
    if (path === '/chat') return [{ label: '总览', path: '/' }, { label: '聊天' }]
    return [{ label: '总览', path: '/' }, { label: '聊天', path: '/chat' }, { label: title }]
  }

  if (path.startsWith('/skills')) {
    if (path === '/skills') return [{ label: '总览', path: '/' }, { label: '技能库' }]
    return [{ label: '总览', path: '/' }, { label: '技能库', path: '/skills' }, { label: title }]
  }

  if (path.startsWith('/settings/')) {
    return [{ label: '总览', path: '/' }, { label: '设置' }, { label: title }]
  }

  if (path.startsWith('/graph/')) {
    return [{ label: '总览', path: '/' }, { label: '数据图' }, { label: title }]
  }

  if (path.startsWith('/monitoring/')) {
    return [{ label: '总览', path: '/' }, { label: '监控' }, { label: title }]
  }

  if (path.startsWith('/playground')) {
    return [{ label: '总览', path: '/' }, { label: '模型测试' }]
  }

  if (path.startsWith('/profile')) {
    return [{ label: '总览', path: '/' }, { label: '个人设置' }]
  }

  return [{ label: '总览', path: '/' }, { label: title }]
}

const routeTitle = computed(() => (route.meta.title as string) ?? 'SoulStore')

const breadcrumbs = computed(() => {
  if (pageBreadcrumbs.value.length > 0) return pageBreadcrumbs.value
  return buildFallbackBreadcrumbs(route.path, routeTitle.value, isAdmin(auth.user))
})

const visibleBreadcrumbs = computed(() => {
  if (breadcrumbs.value.length <= 1) return []
  return breadcrumbs.value
})

const pageTitle = computed(() => {
  const dynamicTitle = breadcrumbs.value[breadcrumbs.value.length - 1]?.label
  if (dynamicTitle && dynamicTitleRouteNames.has(String(route.name ?? ''))) {
    return dynamicTitle
  }
  return routeTitle.value || dynamicTitle || 'SoulStore'
})

const showBackToChat = computed(() => !isAdmin(auth.user) && route.path === '/me')

const options = computed(() => {
  if (isAdmin(auth.user)) {
    return [
      { label: '个人设置', key: 'profile' },
      { label: 'API Key', key: 'apikeys' },
      { type: 'divider' as const },
      { label: '退出登录', key: 'logout' },
    ]
  }
  return [
    { label: '个人中心', key: 'me' },
    { type: 'divider' as const },
    { label: '退出登录', key: 'logout' },
  ]
})

function handleSelect(key: string) {
  if (key === 'logout') {
    auth.logout()
    router.push('/login')
  } else if (key === 'me') {
    router.push('/me')
  } else if (key === 'apikeys') {
    router.push('/settings/apikeys')
  } else if (key === 'profile') {
    router.push('/profile')
  }
}

function go(path: string | undefined) {
  if (path) router.push(path)
}
</script>

<template>
  <header class="flex h-14 items-center justify-between border-b border-gray-200 bg-white px-6">
    <div class="min-w-0">
      <NBreadcrumb v-if="visibleBreadcrumbs.length" class="text-sm text-gray-600">
        <NBreadcrumbItem
          v-for="(item, index) in visibleBreadcrumbs"
          :key="`${item.label}-${index}`"
          :clickable="!!item.path && index < visibleBreadcrumbs.length - 1"
          :on-click="item.path && index < visibleBreadcrumbs.length - 1 ? () => go(item.path) : undefined"
        >
          {{ item.label }}
        </NBreadcrumbItem>
      </NBreadcrumb>
      <div v-else class="flex items-center gap-3">
        <h1 class="truncate text-xl font-semibold text-gray-800">{{ pageTitle }}</h1>
        <NButton v-if="showBackToChat" secondary size="small" @click="router.push('/chat')">
          返回聊天
        </NButton>
      </div>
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
