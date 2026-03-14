<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NTooltip } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopWorkspace } from '../types'
import DesktopIcon from './DesktopIcon.vue'

type SidebarIconName = 'home' | 'workspaces' | 'primary' | 'skills' | 'cron' | 'settings'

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
  { key: 'cron', label: 'Cron', path: '/desktop/cron', icon: 'cron' },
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
    :class="props.collapsed ? 'w-[78px]' : 'w-[236px]'"
  >
    <div class="px-3 pb-2 pt-4">
      <div
        class="sidebar-header-panel flex items-center rounded-[18px] border px-3 py-3"
        :class="props.collapsed ? 'justify-center' : 'gap-3'"
      >
        <NTooltip trigger="hover">
          <template #trigger>
            <button
              type="button"
              class="sidebar-header-trigger flex h-9 w-9 shrink-0 items-center justify-center rounded-[14px] border"
              :aria-label="toggleTitle"
              @click="emit('toggle')"
            >
              <DesktopIcon :name="props.collapsed ? 'sidebar-open' : 'sidebar-close'" :size="15" />
            </button>
          </template>
          {{ toggleTitle }}
        </NTooltip>
        <div v-if="!props.collapsed" class="min-w-0">
          <div class="sidebar-label">Workbench</div>
          <div class="sidebar-heading">导航</div>
        </div>
      </div>
    </div>

    <nav class="desktop-scrollbar flex flex-1 flex-col gap-2 overflow-auto px-3 pb-4 pt-2">
      <NTooltip
        v-for="item in navItems"
        :key="item.key"
        trigger="hover"
        :disabled="!props.collapsed || !getItemTitle(item)"
      >
        <template #trigger>
          <button
            type="button"
            class="sidebar-item group flex items-center rounded-[18px] text-left transition"
            :aria-label="getItemTitle(item) || item.label"
            :aria-current="isItemActive(item) ? 'page' : undefined"
            :class="[
              props.collapsed ? 'mx-auto h-12 w-12 justify-center px-0' : 'w-full gap-3 px-3.5 py-3',
              isItemActive(item)
                ? 'sidebar-item-active'
                : 'sidebar-item-idle',
            ]"
            @click="router.push(item.path)"
          >
            <span
              class="sidebar-item-icon relative flex h-9 w-9 shrink-0 items-center justify-center rounded-[14px] border transition"
              :class="isItemActive(item)
                ? 'sidebar-item-icon-active'
                : 'sidebar-item-icon-idle'"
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
        </template>
        {{ getItemTitle(item) }}
      </NTooltip>
    </nav>

    <div class="border-t border-[var(--desktop-border)] px-3 py-3">
      <div
        class="sidebar-footer"
        :class="props.collapsed ? 'items-center px-2 py-2' : 'items-start px-3 py-3'"
      >
        <div class="sidebar-version-chip">
          v{{ version || '0.0.0' }}
        </div>
        <div v-if="!props.collapsed" class="mt-2 min-w-0">
          <div class="truncate text-[11px] font-semibold text-[var(--desktop-text)]">
            Soul Desktop
          </div>
          <div class="truncate text-[10px] uppercase tracking-[0.14em] text-[var(--desktop-soft)]">
            Workbench shell
          </div>
        </div>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.desktop-sidebar {
  background: linear-gradient(180deg, var(--desktop-sidebar-bg) 0%, rgba(255, 255, 255, 0.16) 100%);
  backdrop-filter: blur(24px);
  box-shadow: inset -1px 0 0 var(--desktop-sidebar-border);
}

:root[data-desktop-theme='dark'] .desktop-sidebar {
  background: linear-gradient(180deg, var(--desktop-sidebar-bg) 0%, rgba(15, 23, 42, 0.14) 100%);
}

.sidebar-label {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.sidebar-header-panel {
  border-color: var(--desktop-border);
  background: var(--desktop-sidebar-footer-bg);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22);
}

.sidebar-header-trigger {
  border-color: color-mix(in srgb, var(--desktop-brand) 14%, transparent);
  background: linear-gradient(180deg, color-mix(in srgb, var(--desktop-brand) 18%, transparent), color-mix(in srgb, var(--desktop-brand) 8%, transparent));
  color: var(--desktop-brand-strong);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.28);
  transition:
    background 0.18s ease,
    color 0.18s ease,
    border-color 0.18s ease;
}

.sidebar-header-trigger:hover {
  background: var(--desktop-sidebar-hover-bg);
  border-color: var(--desktop-border-strong);
  color: var(--desktop-text);
}

.sidebar-heading {
  margin-top: 4px;
  font-size: 13px;
  font-weight: 650;
  letter-spacing: -0.01em;
  color: var(--desktop-text);
}

.sidebar-item {
  position: relative;
  border: 1px solid transparent;
}



.sidebar-item-active {
  border-color: color-mix(in srgb, var(--desktop-brand) 14%, transparent);
  background: var(--desktop-sidebar-active-bg);
  color: var(--desktop-sidebar-active-text);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.24);
}


.sidebar-item-idle {
  color: var(--desktop-sidebar-text);
}

.sidebar-item-idle:hover {
  background: var(--desktop-sidebar-hover-bg);
  border-color: var(--desktop-border);
  color: var(--desktop-text);
}

.sidebar-item-icon {
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22);
}

.sidebar-item-icon-active {
  border-color: transparent;
  background: var(--desktop-sidebar-icon-active);
  color: var(--desktop-sidebar-active-text);
}

.sidebar-item-icon-idle {
  border-color: transparent;
  background: rgba(255, 255, 255, 0.52);
  color: var(--desktop-sidebar-text);
}

:root[data-desktop-theme='dark'] .sidebar-item-icon-idle {
  background: rgba(15, 23, 42, 0.46);
}

.sidebar-footer {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--desktop-border);
  border-radius: 18px;
  background: var(--desktop-sidebar-footer-bg);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.22);
}

.sidebar-version-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 24px;
  padding: 0 8px;
  border: 1px solid var(--desktop-chip-border);
  border-radius: 999px;
  background: var(--desktop-chip-bg);
  color: var(--desktop-muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}
</style>
