<script setup lang="ts">
import { computed, onMounted, provide, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NButton } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import {
  DesktopTitlebarContextKey,
  type DesktopTitlebarAction,
} from '../titlebar'
import DesktopIcon from './DesktopIcon.vue'
import DesktopSidebar from './DesktopSidebar.vue'

const route = useRoute()
const title = computed(() => String(route.meta.title || 'Soul Desktop'))
const hideSidebar = computed(() => Boolean(route.meta.hideSidebar))
const fullBleed = computed(() => Boolean(route.meta.fullBleed))
const lockMainScroll = computed(() =>
  route.matched.some((record) => Boolean(record.meta.contentOverflowHidden)),
)
const titlebarActions = shallowRef<DesktopTitlebarAction[]>([])
const sidebarCollapsed = ref(true)
const sidebarStorageKey = 'soul-desktop.sidebar-collapsed'

const isMac = (window as any).desktop?.env?.platform === 'darwin'

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
}

async function minimizeWindow() {
  await desktopApi.app.minimizeWindow()
}

async function toggleMaximizeWindow() {
  await desktopApi.app.toggleMaximizeWindow()
}

async function closeWindow() {
  await desktopApi.app.closeWindow()
}

function setTitlebarActions(actions: DesktopTitlebarAction[]) {
  titlebarActions.value = actions
}

function clearTitlebarActions() {
  titlebarActions.value = []
}

provide(DesktopTitlebarContextKey, {
  actions: titlebarActions,
  setActions: setTitlebarActions,
  clearActions: clearTitlebarActions,
})

onMounted(() => {
  const stored = window.localStorage.getItem(sidebarStorageKey)
  if (stored === 'true' || stored === 'false') {
    sidebarCollapsed.value = stored === 'true'
  }
})

watch(sidebarCollapsed, (value) => {
  window.localStorage.setItem(sidebarStorageKey, String(value))
})
</script>

<template>
  <div class="flex h-screen flex-col overflow-hidden bg-transparent text-[var(--desktop-text)]">
    <div
      class="titlebar flex h-[var(--desktop-titlebar-height)] shrink-0 items-center border-b border-[var(--desktop-border)] px-4"
      style="-webkit-app-region: drag"
    >
      <div
        v-if="isMac"
        class="w-[76px] shrink-0"
        style="-webkit-app-region: no-drag"
      />

      <div class="flex min-w-0 max-w-[320px] flex-[0_1_320px] items-center gap-3 pl-1">
        <span class="inline-flex shrink-0 rounded-full bg-[var(--desktop-brand-soft)] px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.18em] text-[var(--desktop-brand-strong)]">
          Soul
        </span>
        <div class="min-w-0">
          <div class="truncate text-[13px] font-semibold tracking-[-0.01em] text-[var(--desktop-text)]">
            {{ title }}
          </div>
          <div class="truncate text-[11px] text-[var(--desktop-soft)]">
            SoulStore Desktop
          </div>
        </div>
      </div>

      <div
        class="mx-4 flex min-w-0 flex-1 items-center justify-center"
        style="-webkit-app-region: drag"
      >
        <div
          v-if="titlebarActions.length"
          class="desktop-scrollbar flex max-w-[860px] min-w-0 flex-1 items-center justify-center gap-2 overflow-x-auto py-1"
        >
          <NButton
            v-for="action in titlebarActions"
            :key="action.id"
            size="small"
            :type="action.emphasis === 'primary' ? 'primary' : action.emphasis === 'danger' ? 'error' : undefined"
            :tertiary="action.emphasis !== 'primary'"
            :strong="action.emphasis === 'primary'"
            :loading="action.loading"
            :disabled="action.disabled"
            style="-webkit-app-region: no-drag"
            @click="action.onClick"
          >
            {{ action.label }}
          </NButton>
        </div>
      </div>

      <div
        v-if="!isMac"
        class="flex shrink-0 items-center gap-1 pr-1"
        style="-webkit-app-region: no-drag"
      >
        <button type="button" class="wc-btn" title="Minimize" @click="minimizeWindow">
          <DesktopIcon name="minus" :size="12" />
        </button>
        <button type="button" class="wc-btn" title="Maximize or Restore" @click="toggleMaximizeWindow">
          <DesktopIcon name="maximize" :size="11" />
        </button>
        <button type="button" class="wc-btn wc-btn-close" title="Close" @click="closeWindow">
          <DesktopIcon name="close" :size="12" />
        </button>
      </div>
    </div>

    <div class="flex min-h-0 flex-1 overflow-hidden">
      <DesktopSidebar
        v-if="!hideSidebar"
        :collapsed="sidebarCollapsed"
        @toggle="toggleSidebar"
      />
      <main
        class="flex min-h-0 min-w-0 flex-1 flex-col"
        :class="[
          lockMainScroll ? 'overflow-hidden' : 'overflow-auto',
          fullBleed ? '' : 'px-4 pb-4 pt-4',
        ]"
      >
        <div class="min-h-0 min-w-0 flex-1 w-full">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>

<style scoped>
.titlebar {
  background: var(--desktop-titlebar-bg);
  backdrop-filter: blur(18px);
}

.wc-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: 1px solid transparent;
  border-radius: 10px;
  color: var(--desktop-muted);
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}

.wc-btn:hover {
  background: var(--desktop-window-button-hover-bg);
  border-color: var(--desktop-border);
  color: var(--desktop-text);
}

.wc-btn-close:hover {
  background: var(--desktop-window-close-hover-bg);
  border-color: var(--desktop-window-close-border);
  color: var(--desktop-window-close-text);
}
</style>
