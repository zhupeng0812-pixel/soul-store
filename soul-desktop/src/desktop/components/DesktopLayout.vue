<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NButton } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import {
  DesktopTitlebarContextKey,
  type DesktopTitlebarAction,
} from '../titlebar'
import DesktopIcon from './DesktopIcon.vue'
import DesktopSidebar from './DesktopSidebar.vue'

const route = useRoute()
const desktopCommands = useDesktopCommands()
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

function openCommandPalette() {
  desktopCommands.openPalette('commands')
}

function openQuickOpen() {
  desktopCommands.openPalette('quick-open')
}

function openShortcutHelp() {
  desktopCommands.openPalette('help')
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
  desktopCommands.setSidebarToggle(toggleSidebar)
})

onBeforeUnmount(() => {
  desktopCommands.setSidebarToggle(null)
})

watch(sidebarCollapsed, (value) => {
  window.localStorage.setItem(sidebarStorageKey, String(value))
  desktopCommands.setSidebarCollapsed(value)
}, { immediate: true })
</script>

<template>
  <div class="desktop-shell flex h-screen flex-col overflow-hidden bg-transparent text-[var(--desktop-text)]">
    <div
      class="titlebar flex h-[var(--desktop-titlebar-height)] shrink-0 items-center border-b border-[var(--desktop-border)] px-5"
      style="-webkit-app-region: drag"
    >
      <div
        v-if="isMac"
        class="w-[76px] shrink-0"
        style="-webkit-app-region: no-drag"
      />

      <div class="desktop-titlebar-brand flex min-w-0 max-w-[360px] flex-[0_1_360px] items-center gap-3 pl-1">
        <span class="desktop-titlebar-badge">
          Soul
        </span>
        <div class="desktop-titlebar-meta min-w-0">
          <div class="desktop-titlebar-title truncate text-[13px] font-semibold tracking-[-0.015em] text-[var(--desktop-text)]">
            {{ title }}
          </div>
          <div class="desktop-titlebar-subtitle truncate text-[10px] text-[var(--desktop-soft)]">
            SoulStore Workbench
          </div>
        </div>
      </div>

      <div
        class="desktop-titlebar-actions-shell mx-4 flex min-w-0 flex-1 items-center justify-center"
        style="-webkit-app-region: drag"
      >
        <div
          class="desktop-titlebar-tools flex shrink-0 items-center gap-2"
          style="-webkit-app-region: no-drag"
        >
          <NButton size="small" tertiary @click="openCommandPalette">
            命令面板
          </NButton>
          <NButton size="small" tertiary @click="openQuickOpen">
            快速打开
          </NButton>
          <NButton size="small" tertiary @click="openShortcutHelp">
            快捷键
          </NButton>
        </div>
        <div
          v-if="titlebarActions.length"
          class="desktop-titlebar-actions desktop-scrollbar flex max-w-[860px] min-w-0 flex-1 items-center justify-center gap-2 overflow-x-auto py-1"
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

    <div class="desktop-shell-body flex min-h-0 flex-1 overflow-hidden">
      <DesktopSidebar
        v-if="!hideSidebar"
        :collapsed="sidebarCollapsed"
        @toggle="toggleSidebar"
      />
      <main
        class="desktop-shell-main flex min-h-0 min-w-0 flex-1 flex-col"
        :class="[
          lockMainScroll ? 'overflow-hidden' : 'overflow-auto',
          fullBleed ? '' : 'px-[var(--desktop-page-gutter)] pb-[var(--desktop-page-gutter)] pt-4',
        ]"
      >
        <div class="desktop-shell-stage min-h-0 min-w-0 flex-1 w-full">
          <router-view />
        </div>
      </main>
    </div>
  </div>
</template>

<style scoped>
.desktop-shell {
  position: relative;
  isolation: isolate;
}

.titlebar {
  background: linear-gradient(180deg, var(--desktop-titlebar-bg) 0%, rgba(255, 255, 255, 0.08) 100%);
  backdrop-filter: blur(20px);
  box-shadow: inset 0 -1px 0 var(--desktop-titlebar-border);
}

:root[data-desktop-theme='dark'] .titlebar {
  background: linear-gradient(180deg, var(--desktop-titlebar-bg) 0%, rgba(255, 255, 255, 0.02) 100%);
}

.desktop-titlebar-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 56px;
  padding: 6px 12px;
  border: 1px solid rgba(24, 155, 87, 0.14);
  border-radius: 999px;
  background: linear-gradient(180deg, rgba(24, 155, 87, 0.16), rgba(24, 155, 87, 0.08));
  color: var(--desktop-brand-strong);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.3);
}

.desktop-titlebar-meta {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.desktop-titlebar-title {
  line-height: 1.05;
}

.desktop-titlebar-subtitle {
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.desktop-titlebar-actions {
  border: 1px solid var(--desktop-border);
  border-radius: 16px;
  padding: 6px;
  background: rgba(255, 255, 255, 0.38);
  backdrop-filter: blur(18px);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.26);
}

:root[data-desktop-theme='dark'] .desktop-titlebar-actions {
  background: rgba(15, 23, 42, 0.4);
}

.desktop-titlebar-actions :deep(.n-button) {
  --n-height: 30px;
  --n-border-radius: 12px;
  box-shadow: none;
}

.desktop-titlebar-tools {
  margin-right: 14px;
}

.desktop-titlebar-tools :deep(.n-button) {
  --n-height: 30px;
  --n-border-radius: 12px;
  box-shadow: none;
}

.desktop-shell-main {
  position: relative;
  isolation: isolate;
}

.desktop-shell-main::before {
  content: "";
  position: absolute;
  inset: 8px 10px 10px 0;
  border: 1px solid var(--desktop-border);
  border-radius: 26px;
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.08), rgba(255, 255, 255, 0.02));
  pointer-events: none;
  opacity: 0.92;
}

:root[data-desktop-theme='dark'] .desktop-shell-main::before {
  background: linear-gradient(180deg, rgba(255, 255, 255, 0.03), rgba(255, 255, 255, 0));
}

.desktop-shell-stage {
  position: relative;
  z-index: 1;
}

.wc-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  border: 1px solid var(--desktop-border);
  border-radius: 10px;
  color: var(--desktop-muted);
  background: rgba(255, 255, 255, 0.22);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.24);
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease;
}

.wc-btn:hover {
  background: var(--desktop-window-button-hover-bg);
  border-color: var(--desktop-border-strong);
  color: var(--desktop-text);
}

.wc-btn-close:hover {
  background: var(--desktop-window-close-hover-bg);
  border-color: var(--desktop-window-close-border);
  color: var(--desktop-window-close-text);
}
</style>
