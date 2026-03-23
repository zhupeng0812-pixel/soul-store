<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import DesktopIcon from './DesktopIcon.vue'

type TopNavIconName = 'home' | 'workspaces' | 'settings'

interface TopNavItem {
  key: string
  label: string
  path: string
  icon: TopNavIconName
}

const route = useRoute()
const router = useRouter()

const navItems: TopNavItem[] = [
  { key: 'home', label: '首页', path: '/desktop/home', icon: 'home' },
  { key: 'workspaces', label: '工作区', path: '/desktop/workspaces', icon: 'workspaces' },
  { key: 'settings', label: '设置', path: '/desktop/settings', icon: 'settings' },
]

const activeKey = computed(() => {
  const routeName = route.name ? String(route.name) : ''
  if (
    routeName === 'DesktopWorkspaces'
    || routeName.startsWith('DesktopWorkspace')
    || routeName === 'DesktopCron'
    || routeName === 'DesktopSkills'
  ) {
    return 'workspaces'
  }
  if (routeName === 'DesktopSettings') {
    return 'settings'
  }
  return 'home'
})

const routeName = computed(() => (route.name ? String(route.name) : ''))
const inWorkspaceRoute = computed(() => routeName.value.startsWith('DesktopWorkspace'))

function handleNavClick(item: TopNavItem) {
  if (item.key === 'workspaces' && inWorkspaceRoute.value) {
    return
  }
  if (activeKey.value === item.key && route.path === item.path) {
    return
  }
  void router.push(item.path)
}
</script>

<template>
  <nav class="desktop-top-nav min-w-0 shrink-0">
    <div class="desktop-top-nav-track desktop-scrollbar flex min-w-0 items-center overflow-x-auto">
      <button
        v-for="item in navItems"
        :key="item.key"
        type="button"
        class="desktop-top-nav-item"
        :aria-current="activeKey === item.key ? 'page' : undefined"
        :class="activeKey === item.key ? 'desktop-top-nav-item--active' : 'desktop-top-nav-item--idle'"
        @click="handleNavClick(item)"
      >
        <span class="desktop-top-nav-icon" aria-hidden="true">
          <DesktopIcon :name="item.icon" :size="16" />
        </span>
        <span class="desktop-top-nav-label">{{ item.label }}</span>
      </button>
    </div>
  </nav>
</template>

<style scoped>
.desktop-top-nav {
  min-width: 0;
  -webkit-app-region: no-drag;
}

.desktop-top-nav-track {
  gap: 5px;
}

.desktop-top-nav-item {
  display: inline-flex;
  min-width: 45px;
  min-height: 50px;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 2px;
  border: 1px solid transparent;
  border-radius: 10px;
  padding: 4px 0;
  background: transparent;
  color: var(--desktop-muted);
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
  -webkit-app-region: no-drag;
}

.desktop-top-nav-item--active {
  border-color: transparent;
  background: transparent;
  color: var(--desktop-brand-strong);
}

.desktop-top-nav-item--idle:hover {
  border-color: transparent;
  background: transparent;
  color: var(--desktop-text);
}

.desktop-top-nav-icon {
  display: inline-flex;
  min-height: 18px;
  align-items: center;
  justify-content: center;
}

.desktop-top-nav-label {
  font-size: 10px;
  line-height: 1;
  white-space: nowrap;
}
</style>
