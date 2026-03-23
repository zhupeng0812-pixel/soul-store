<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter, type RouteLocationRaw } from 'vue-router'
import { NTooltip } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopWorkspace } from '../types'
import { buildWorkspaceDefaultRouteTarget } from '../workspace/use-workspace-switcher'
import DesktopIcon from './DesktopIcon.vue'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'

type SidebarIconName = 'home' | 'workspaces' | 'primary' | 'cron' | 'settings'

interface SidebarNavItem {
  key: string
  label: string
  path: string
  target?: RouteLocationRaw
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
  { key: 'cron', label: '定时任务', path: '/desktop/cron', icon: 'cron' },
  { key: 'settings', label: '\u8bbe\u7f6e', path: '/desktop/settings', icon: 'settings' },
]

const navItems = computed<SidebarNavItem[]>(() => {
  const items = [...baseNavItems]
  if (primaryWorkspace.value) {
    const primaryWorkspacePath = `/desktop/workspaces/${primaryWorkspace.value.workspaceId}`
    items.splice(2, 0, {
      key: 'primary-workspace',
      label: '\u4e3b\u5de5\u4f5c\u533a',
      path: primaryWorkspacePath,
      target: buildWorkspaceDefaultRouteTarget(primaryWorkspace.value),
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
    class="desktop-sidebar flex h-full shrink-0 flex-col overflow-x-hidden border-r border-[var(--desktop-border)] transition-[width] duration-200"
    :class="props.collapsed ? 'w-[56px]' : 'w-[188px]'"
  >
    <div class="px-2 pb-1.5 pt-2">
      <div
        class="sidebar-header-panel flex items-center"
        :class="props.collapsed ? 'justify-center' : 'gap-2 px-1'"
      >
        <NTooltip trigger="hover">
          <template #trigger>
            <button
              type="button"
              class="sidebar-header-trigger flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] border"
              :aria-label="toggleTitle"
              @click="emit('toggle')"
            >
              <DesktopIcon :name="props.collapsed ? 'sidebar-open' : 'sidebar-close'" :size="15" />
            </button>
          </template>
          {{ toggleTitle }}
        </NTooltip>
        <div v-if="!props.collapsed" class="min-w-0 flex-1">
          <div class="sidebar-heading">Soul Desktop</div>
          <div class="sidebar-label">Workbench</div>
        </div>
      </div>
    </div>

    <nav class="desktop-scrollbar flex flex-1 flex-col gap-1 overflow-y-auto overflow-x-hidden px-2 pb-2 pt-1.5">
      <NTooltip
        v-for="item in navItems"
        :key="item.key"
        trigger="hover"
        :disabled="!props.collapsed || !getItemTitle(item)"
      >
        <template #trigger>
          <button
            type="button"
            class="sidebar-item group flex items-center rounded-[10px] text-left transition"
            :aria-label="getItemTitle(item) || item.label"
            :aria-current="isItemActive(item) ? 'page' : undefined"
            :class="[
              props.collapsed ? 'mx-auto h-10 w-10 justify-center px-0' : 'w-full gap-2.5 px-2 py-1.5',
              isItemActive(item)
                ? 'sidebar-item-active'
                : 'sidebar-item-idle',
            ]"
            @click="router.push(item.target || item.path)"
          >
            <span
              class="sidebar-item-icon relative flex h-8 w-8 shrink-0 items-center justify-center rounded-[10px] border transition"
              :class="isItemActive(item)
                ? 'sidebar-item-icon-active'
                : 'sidebar-item-icon-idle'"
            >
              <DesktopIcon :name="item.icon" :size="15" />
              <span
                v-if="item.workspaceId && shouldShowPrimaryWorkspaceDot"
                class="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-full bg-[var(--desktop-brand-strong)] ring-2 ring-[var(--desktop-panel-strong)]"
              />
            </span>
            <div v-if="!props.collapsed" class="min-w-0 flex-1">
              <DesktopOverflowTooltip class="truncate text-[12px] font-medium" :content="item.label">
                {{ item.label }}
              </DesktopOverflowTooltip>
              <DesktopOverflowTooltip
                v-if="item.workspaceId && primaryWorkspace?.name"
                class="truncate text-[10px] text-[var(--desktop-soft)]"
                :content="primaryWorkspace.name"
              >
                {{ primaryWorkspace.name }}
              </DesktopOverflowTooltip>
            </div>
          </button>
        </template>
        {{ getItemTitle(item) }}
      </NTooltip>
    </nav>

    <div
      class="border-t border-[var(--desktop-border)] py-2"
      :class="props.collapsed ? 'px-1.5' : 'px-2'"
    >
      <div
        class="sidebar-footer"
        :class="props.collapsed ? 'items-center' : 'items-start gap-1'"
      >
        <div
          class="sidebar-version-chip"
          :class="props.collapsed ? 'sidebar-version-chip-collapsed' : ''"
        >
          v{{ version || '0.0.0' }}
        </div>
        <div v-if="!props.collapsed" class="min-w-0">
          <div class="truncate text-[10px] uppercase tracking-[0.14em] text-[var(--desktop-soft)]">
            Shell
          </div>
        </div>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.desktop-sidebar {
  background: var(--desktop-sidebar-bg);
  box-shadow: inset -1px 0 0 var(--desktop-sidebar-border);
}

.sidebar-label {
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.14em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.sidebar-header-panel {
  min-height: 32px;
}

.sidebar-header-trigger {
  border-color: var(--desktop-chip-border);
  background: var(--desktop-chip-bg);
  color: var(--desktop-muted);
  transition:
    background 0.18s ease,
    color 0.18s ease,
    border-color 0.18s ease;
}

.sidebar-header-trigger:hover {
  background: var(--desktop-chip-hover-bg);
  border-color: var(--desktop-chip-hover-border);
  color: var(--desktop-brand-strong);
}

.sidebar-heading {
  font-size: 12px;
  font-weight: 650;
  letter-spacing: -0.01em;
  color: var(--desktop-text);
}

.sidebar-item {
  position: relative;
  border: 1px solid transparent;
}



.sidebar-item-active {
  border-color: var(--desktop-chip-hover-border);
  background: var(--desktop-sidebar-active-bg);
  color: var(--desktop-sidebar-active-text);
}


.sidebar-item-idle {
  color: var(--desktop-sidebar-text);
}

.sidebar-item-idle:hover {
  background: var(--desktop-sidebar-hover-bg);
  border-color: var(--desktop-border);
  color: var(--desktop-text);
}

.sidebar-item-icon-active {
  border-color: color-mix(in srgb, var(--desktop-brand) 18%, var(--desktop-border));
  background: var(--desktop-sidebar-icon-active);
  color: var(--desktop-sidebar-active-text);
}

.sidebar-item-icon-idle {
  border-color: transparent;
  background: transparent;
  color: var(--desktop-sidebar-text);
}

.sidebar-footer {
  display: flex;
  flex-direction: column;
  min-width: 0;
  overflow: hidden;
}

.sidebar-version-chip {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 20px;
  padding: 0 6px;
  max-width: 100%;
  border: 1px solid var(--desktop-chip-border);
  border-radius: 999px;
  background: var(--desktop-chip-bg);
  color: var(--desktop-muted);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  white-space: nowrap;
}

.sidebar-version-chip-collapsed {
  min-height: 18px;
  padding: 0 4px;
  font-size: 9px;
  letter-spacing: 0.02em;
}
</style>
