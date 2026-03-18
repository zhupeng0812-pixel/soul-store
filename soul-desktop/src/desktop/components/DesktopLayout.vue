<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NTooltip, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import { DesktopLayoutChromeContextKey } from '../layout/context'
import {
  DesktopTitlebarContextKey,
  type DesktopTitlebarAction,
} from '../titlebar'
import type { DesktopIconName } from './desktop-icon-names'
import { normalizeSafeExternalUrl } from '../../../shared/external-links.mjs'
import DesktopIcon from './DesktopIcon.vue'
import DesktopTopNav from './DesktopTopNav.vue'

const route = useRoute()
const desktopCommands = useDesktopCommands()
const message = useMessage()
const hideSidebar = computed(() => Boolean(route.meta.hideSidebar))
const fullBleed = computed(() => Boolean(route.meta.fullBleed))
const lockMainScroll = computed(() =>
  route.matched.some((record) => Boolean(record.meta.contentOverflowHidden)),
)
const titlebarActions = shallowRef<DesktopTitlebarAction[]>([])
const sidebarCollapsed = ref(true)
const sidebarStorageKey = 'soul-desktop.sidebar-collapsed'
const feedbackFormUrl = normalizeSafeExternalUrl(
  'https://alidocs.dingtalk.com/notable/share/form/v01J9LnW6j6Q7MEZlvD_2vM99EP_ciphHVL',
)

const isMac = (window as any).desktop?.env?.platform === 'darwin'
const centerTitlebarActions = computed(() =>
  titlebarActions.value.filter((action) => action.placement !== 'right'),
)
const rightTitlebarActions = computed(() =>
  titlebarActions.value.filter((action) => action.placement === 'right'),
)

const fallbackActionIcons: Record<string, DesktopIconName> = {
  'cloud-login': 'cloud',
  'rename-workspace': 'edit',
  'refresh-runtime': 'refresh',
  'remove-workspace': 'trash',
  'edit-runtime-config': 'settings',
  'restart-runtime': 'refresh',
  'delete-remote-runtime': 'trash',
  'upgrade-shell': 'handoff',
  'clone-workspace': 'copy',
}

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

async function openFeedbackForm() {
  if (!feedbackFormUrl) {
    message.error('建议反馈链接无效')
    return
  }
  try {
    await desktopApi.app.openExternal(feedbackFormUrl)
  } catch (error) {
    console.error('Failed to open feedback form', error)
    message.error('无法打开建议反馈表单')
  }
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

function resolveActionIcon(action: DesktopTitlebarAction) {
  return action.icon || fallbackActionIcons[action.id] || null
}

provide(DesktopTitlebarContextKey, {
  actions: titlebarActions,
  setActions: setTitlebarActions,
  clearActions: clearTitlebarActions,
})

provide(DesktopLayoutChromeContextKey, {
  sidebarCollapsed,
  toggleSidebar,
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
      class="titlebar flex h-[var(--desktop-titlebar-height)] shrink-0 items-center border-b border-[var(--desktop-border)] px-3.5"
      style="-webkit-app-region: drag"
    >
      <div
        v-if="isMac"
        class="w-[76px] shrink-0"
        style="-webkit-app-region: no-drag"
      />

      <div
        class="desktop-titlebar-leading flex min-w-0 flex-[0_0_auto] items-center gap-2"
        style="-webkit-app-region: no-drag"
      >
        <span class="desktop-titlebar-badge">
          Soul
        </span>
        <DesktopTopNav v-if="!hideSidebar" />
      </div>

      <div
        class="desktop-titlebar-actions-shell mx-1 flex min-w-0 flex-1 items-center justify-center"
        style="-webkit-app-region: drag"
      >
        <div
          v-if="centerTitlebarActions.length"
          class="desktop-titlebar-actions desktop-scrollbar flex max-w-[860px] min-w-0 items-center gap-2 overflow-x-auto"
        >
          <template v-for="action in centerTitlebarActions" :key="action.id">
            <button
              type="button"
              class="desktop-titlebar-stack-button"
              :class="[
                action.emphasis === 'primary'
                  ? 'desktop-titlebar-stack-button--primary'
                  : action.emphasis === 'danger'
                    ? 'desktop-titlebar-stack-button--danger'
                    : 'desktop-titlebar-stack-button--default',
                action.loading ? 'desktop-titlebar-stack-button--loading' : '',
              ]"
              :aria-label="action.label"
              :disabled="action.disabled || action.loading"
              style="-webkit-app-region: no-drag"
              @click="action.onClick"
            >
              <span class="desktop-titlebar-stack-button__icon-shell">
                <span
                  v-if="action.loading"
                  class="desktop-titlebar-stack-spinner"
                  aria-hidden="true"
                />
                <DesktopIcon v-else-if="resolveActionIcon(action)" :name="resolveActionIcon(action)!" :size="18" />
              </span>
              <span class="desktop-titlebar-stack-button__label">{{ action.label }}</span>
            </button>
          </template>
        </div>
      </div>

      <div
        class="desktop-titlebar-right-shell flex shrink-0 items-center"
        style="-webkit-app-region: no-drag"
      >
        <div
          v-if="rightTitlebarActions.length"
          class="desktop-titlebar-actions desktop-scrollbar flex max-w-[560px] items-center overflow-x-auto"
        >
          <template v-for="action in rightTitlebarActions" :key="action.id">
            <button
              type="button"
              class="desktop-titlebar-stack-button"
              :class="[
                action.emphasis === 'primary'
                  ? 'desktop-titlebar-stack-button--primary'
                  : action.emphasis === 'danger'
                    ? 'desktop-titlebar-stack-button--danger'
                    : 'desktop-titlebar-stack-button--default',
                action.loading ? 'desktop-titlebar-stack-button--loading' : '',
              ]"
              :aria-label="action.label"
              :disabled="action.disabled || action.loading"
              @click="action.onClick"
            >
              <span class="desktop-titlebar-stack-button__icon-shell">
                <span
                  v-if="action.loading"
                  class="desktop-titlebar-stack-spinner"
                  aria-hidden="true"
                />
                <DesktopIcon v-else-if="resolveActionIcon(action)" :name="resolveActionIcon(action)!" :size="18" />
              </span>
              <span class="desktop-titlebar-stack-button__label">{{ action.label }}</span>
            </button>
          </template>
        </div>

        <div class="desktop-titlebar-tools flex shrink-0 items-center">
          <button
            type="button"
            class="desktop-titlebar-stack-button desktop-titlebar-stack-button--default"
            aria-label="命令面板"
            @click="openCommandPalette"
          >
            <span class="desktop-titlebar-stack-button__icon-shell">
              <DesktopIcon name="command" :size="18" />
            </span>
            <span class="desktop-titlebar-stack-button__label">命令面板</span>
          </button>
          <button
            type="button"
            class="desktop-titlebar-stack-button desktop-titlebar-stack-button--default"
            aria-label="快速打开"
            @click="openQuickOpen"
          >
            <span class="desktop-titlebar-stack-button__icon-shell">
              <DesktopIcon name="quick-open" :size="18" />
            </span>
            <span class="desktop-titlebar-stack-button__label">快速打开</span>
          </button>
          <button
            type="button"
            class="desktop-titlebar-stack-button desktop-titlebar-stack-button--default"
            aria-label="快捷键"
            @click="openShortcutHelp"
          >
            <span class="desktop-titlebar-stack-button__icon-shell">
              <DesktopIcon name="keyboard" :size="18" />
            </span>
            <span class="desktop-titlebar-stack-button__label">快捷键</span>
          </button>
        </div>

        <button
          type="button"
          class="desktop-titlebar-stack-button desktop-titlebar-stack-button--default"
          aria-label="建议反馈"
          @click="openFeedbackForm"
        >
          <span class="desktop-titlebar-stack-button__icon-shell">
            <DesktopIcon name="feedback" :size="18" />
          </span>
          <span class="desktop-titlebar-stack-button__label">反馈</span>
        </button>

        <div class="flex shrink-0 items-center gap-1">
          <template v-if="!isMac">
            <NTooltip trigger="hover">
              <template #trigger>
                <button type="button" class="wc-btn ml-2" aria-label="Minimize" @click="minimizeWindow">
                  <DesktopIcon name="minus" :size="20" />
                </button>
              </template>
              Minimize
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="wc-btn ml-2"
                  aria-label="Maximize or Restore"
                  @click="toggleMaximizeWindow"
                >
                  <DesktopIcon name="maximize" :size="20" />
                </button>
              </template>
              Maximize or Restore
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="wc-btn wc-btn-close ml-2"
                  aria-label="Close"
                  @click="closeWindow"
                >
                  <DesktopIcon name="close" :size="20" />
                </button>
              </template>
              Close
            </NTooltip>
          </template>
        </div>
      </div>
    </div>

    <div class="desktop-shell-body flex min-h-0 flex-1 overflow-hidden">
      <main
        class="desktop-shell-main flex min-h-0 min-w-0 flex-1 flex-col"
        :class="[
          lockMainScroll ? 'overflow-hidden' : 'overflow-auto',
          fullBleed ? '' : 'px-[var(--desktop-page-gutter)] pb-[var(--desktop-page-gutter)] pt-3',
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
  background: var(--desktop-titlebar-bg);
  box-shadow: inset 0 -1px 0 var(--desktop-titlebar-border);
}

.desktop-titlebar-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 48px;
  min-height: 28px;
  padding: 4px 10px;
  border: 1px solid var(--desktop-chip-border);
  border-radius: 10px;
  background: var(--desktop-chip-bg);
  color: var(--desktop-brand-strong);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
}

.desktop-titlebar-leading {
  max-width: min(520px, 46vw);
}

.desktop-titlebar-actions {
  gap: 5px;
  border: none;
  border-radius: 0;
  padding: 0;
  background: transparent;
}

.desktop-shell-main {
  position: relative;
  isolation: isolate;
}

.desktop-titlebar-right-shell {
  min-width: 0;
  gap: 5px;
}

.desktop-titlebar-tools {
  gap: 5px;
}

.desktop-titlebar-stack-button {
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
    color 0.15s ease,
    opacity 0.15s ease;
}

.desktop-titlebar-stack-button:hover {
  background: transparent;
  border-color: transparent;
  color: var(--desktop-text);
}

.desktop-titlebar-stack-button:disabled {
  opacity: 0.46;
  cursor: not-allowed;
}

.desktop-titlebar-stack-button--primary {
  border-color: transparent;
  background: transparent;
  color: var(--desktop-brand-strong);
}

.desktop-titlebar-stack-button--primary:hover {
  color: var(--desktop-brand-strong);
}

.desktop-titlebar-stack-button--danger {
  color: #b42318;
}

.desktop-titlebar-stack-button__icon-shell {
  display: inline-flex;
  min-height: 18px;
  align-items: center;
  justify-content: center;
}

.desktop-titlebar-stack-button__label {
  font-size: 10px;
  line-height: 1;
  white-space: nowrap;
}

.desktop-titlebar-stack-spinner {
  width: 14px;
  height: 14px;
  border: 2px solid currentColor;
  border-right-color: transparent;
  border-radius: 999px;
  animation: desktop-titlebar-spin 0.72s linear infinite;
}

@keyframes desktop-titlebar-spin {
  to {
    transform: rotate(360deg);
  }
}

.desktop-shell-stage {
  position: relative;
  z-index: 1;
}

.wc-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border: 1px solid var(--desktop-border);
  border-radius: 8px;
  color: var(--desktop-muted);
  background: transparent;
  transition:
    background 0.15s ease,
    border-color 0.15s ease,
    color 0.15s ease,
    opacity 0.15s ease;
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
