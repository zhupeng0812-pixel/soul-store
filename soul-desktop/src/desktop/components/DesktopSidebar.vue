<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { desktopApi } from '../api/desktop'
import type { DesktopWorkspace } from '../types'
import DesktopIcon from './DesktopIcon.vue'

type SidebarIconName = 'home' | 'workspaces' | 'primary' | 'skills' | 'settings'

interface SidebarNavItem {
  key: string
  label: string
  path: string
  icon: SidebarIconName
  workspaceId?: string
}

const props = defineProps<{
  collapsed: boolean
}>()

const emit = defineEmits<{
  (e: 'toggle'): void
}>()

const route = useRoute()
const router = useRouter()
const version = ref('')
const primaryWorkspace = ref<DesktopWorkspace | null>(null)
const primaryWorkspaceSeenId = ref('')

const workspaceUpdatedEvent = 'desktop:workspaces-updated'
const primaryWorkspaceSeenStorageKey = 'soul-desktop.sidebar.primary-workspace-seen'

const baseNavItems: SidebarNavItem[] = [
  { key: 'home', label: '\u9996\u9875', path: '/desktop/home', icon: 'home' },
  { key: 'workspaces', label: '\u5de5\u4f5c\u533a', path: '/desktop/workspaces', icon: 'workspaces' },
  { key: 'skills', label: '\u6280\u80fd', path: '/desktop/skills', icon: 'skills' },
  { key: 'settings', label: '\u8bbe\u7f6e', path: '/desktop/settings', icon: 'settings' },
]

const navItems = computed<SidebarNavItem[]>(() => {
  const items = [...baseNavItems]
  if (primaryWorkspace.value) {
    items.splice(2, 0, {
      key: 'primary-workspace',
      label: '\u4e3b\u5de5\u4f5c\u533a',
      path: `/desktop/workspaces/${primaryWorkspace.value.workspaceId}`,
      icon: 'primary',
      workspaceId: primaryWorkspace.value.workspaceId,
    })
  }
  return items
})

const toggleTitle = computed(() =>
  props.collapsed ? '\u5c55\u5f00\u5bfc\u822a' : '\u6536\u8d77\u5bfc\u822a',
)

const shouldShowPrimaryWorkspaceDot = computed(
  () =>
    Boolean(primaryWorkspace.value) &&
    primaryWorkspaceSeenId.value !== primaryWorkspace.value?.workspaceId,
)

function isItemActive(item: SidebarNavItem) {
  if (item.workspaceId) {
    return route.path === item.path || route.path.startsWith(`${item.path}/`)
  }
  if (item.key === 'workspaces') {
    return route.name === 'DesktopWorkspaces'
  }
  return route.path === item.path || route.path.startsWith(`${item.path}/`)
}

function getItemTitle(item: SidebarNavItem) {
  if (!props.collapsed) return undefined
  if (item.workspaceId && primaryWorkspace.value?.name) {
    return `${item.label} · ${primaryWorkspace.value.name}`
  }
  return item.label
}

async function loadPrimaryWorkspace() {
  const workspaces = await desktopApi.workspaces.list().catch(() => [] as DesktopWorkspace[])
  primaryWorkspace.value =
    workspaces.find((item) => item.primary && item.workspaceType === 'remote_shell') || null
}

function readSeenPrimaryWorkspaceId() {
  try {
    return window.localStorage.getItem(primaryWorkspaceSeenStorageKey) || ''
  } catch {
    return ''
  }
}

function writeSeenPrimaryWorkspaceId(workspaceId: string) {
  try {
    if (!workspaceId) {
      window.localStorage.removeItem(primaryWorkspaceSeenStorageKey)
      return
    }
    window.localStorage.setItem(primaryWorkspaceSeenStorageKey, workspaceId)
  } catch {
    // Ignore localStorage failures.
  }
}

function isVisitingPrimaryWorkspace() {
  if (!primaryWorkspace.value) return false
  const primaryPath = `/desktop/workspaces/${primaryWorkspace.value.workspaceId}`
  return route.path === primaryPath || route.path.startsWith(`${primaryPath}/`)
}

function markPrimaryWorkspaceSeen(workspaceId: string) {
  primaryWorkspaceSeenId.value = workspaceId
  writeSeenPrimaryWorkspaceId(workspaceId)
}

function syncPrimaryWorkspaceSeenState() {
  if (!primaryWorkspace.value) {
    primaryWorkspaceSeenId.value = ''
    return
  }
  if (isVisitingPrimaryWorkspace()) {
    markPrimaryWorkspaceSeen(primaryWorkspace.value.workspaceId)
    return
  }
  primaryWorkspaceSeenId.value = readSeenPrimaryWorkspaceId()
}

async function loadSidebarState() {
  const [nextVersion] = await Promise.all([
    desktopApi.app.getVersion().catch(() => ''),
    loadPrimaryWorkspace(),
  ])
  version.value = nextVersion
  syncPrimaryWorkspaceSeenState()
}

function handleWorkspacesUpdated() {
  void loadPrimaryWorkspace().then(() => {
    syncPrimaryWorkspaceSeenState()
  })
}

onMounted(() => {
  void loadSidebarState()
  window.addEventListener(workspaceUpdatedEvent, handleWorkspacesUpdated)
})

onBeforeUnmount(() => {
  window.removeEventListener(workspaceUpdatedEvent, handleWorkspacesUpdated)
})

watch(
  () => route.path,
  () => {
    if (isVisitingPrimaryWorkspace() && primaryWorkspace.value) {
      markPrimaryWorkspaceSeen(primaryWorkspace.value.workspaceId)
    }
  },
)

watch(
  () => primaryWorkspace.value?.workspaceId || '',
  () => {
    syncPrimaryWorkspaceSeenState()
  },
)
</script>

<template>
  <aside
    class="desktop-sidebar flex h-full shrink-0 flex-col border-r border-[var(--desktop-border)] transition-[width] duration-200"
    :class="props.collapsed ? 'w-[72px]' : 'w-[224px]'"
  >
    <nav class="desktop-scrollbar flex flex-1 flex-col gap-1 overflow-auto px-3 py-4">
      <button
        v-for="item in navItems"
        :key="item.key"
        type="button"
        class="group flex items-center rounded-2xl text-left transition"
        :title="getItemTitle(item)"
        :class="[
          props.collapsed ? 'mx-auto h-11 w-11 justify-center px-0' : 'w-full gap-3 px-3 py-2.5',
          isItemActive(item)
            ? 'bg-[var(--desktop-sidebar-active-bg)] text-[var(--desktop-sidebar-active-text)]'
            : 'text-[var(--desktop-sidebar-text)] hover:bg-black/5 hover:text-slate-900',
        ]"
        @click="router.push(item.path)"
      >
        <span
          class="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border transition"
          :class="isItemActive(item)
            ? 'border-transparent bg-[var(--desktop-sidebar-icon-active)] text-[var(--desktop-sidebar-active-text)]'
            : 'border-transparent bg-white text-[var(--desktop-sidebar-text)] group-hover:border-[var(--desktop-border)] group-hover:text-slate-900'"
        >
          <DesktopIcon :name="item.icon" :size="15" />
          <span
            v-if="item.workspaceId && shouldShowPrimaryWorkspaceDot"
            class="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full bg-[var(--desktop-brand-strong)] ring-2 ring-white"
          />
        </span>
        <div v-if="!props.collapsed" class="min-w-0 flex-1">
          <div class="truncate text-[13px] font-medium">{{ item.label }}</div>
          <div
            v-if="item.workspaceId && primaryWorkspace?.name"
            class="truncate text-[11px] text-[var(--desktop-soft)]"
          >
            {{ primaryWorkspace.name }}
          </div>
        </div>
      </button>
    </nav>

    <div class="border-t border-[var(--desktop-border)] px-3 py-3">
      <div
        class="flex items-center"
        :class="props.collapsed ? 'justify-center' : 'justify-between gap-3'"
      >
        <div v-if="!props.collapsed" class="min-w-0">
          <div class="truncate text-[11px] font-medium text-slate-700">
            Soul Desktop
          </div>
          <div class="truncate text-[10px] text-[var(--desktop-soft)]">
            v{{ version || '0.0.0' }}
          </div>
        </div>
        <button
          type="button"
          class="sidebar-toggle flex h-9 w-9 items-center justify-center rounded-xl"
          :title="toggleTitle"
          @click="emit('toggle')"
        >
          <DesktopIcon :name="props.collapsed ? 'sidebar-open' : 'sidebar-close'" :size="16" />
        </button>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.desktop-sidebar {
  background: var(--desktop-sidebar-bg);
  backdrop-filter: blur(18px);
}

.sidebar-toggle {
  color: var(--desktop-sidebar-text);
  transition:
    background 0.18s ease,
    color 0.18s ease;
}

.sidebar-toggle:hover {
  background: rgba(15, 23, 42, 0.05);
  color: var(--desktop-text);
}
</style>
