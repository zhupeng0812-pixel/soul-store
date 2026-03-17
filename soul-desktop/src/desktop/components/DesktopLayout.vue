<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'
import { NButton, NTooltip, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import {
  DesktopTitlebarContextKey,
  type DesktopTitlebarAction,
} from '../titlebar'
import { normalizeSafeExternalUrl } from '../../../shared/external-links.mjs'
import DesktopIcon from './DesktopIcon.vue'
import DesktopSidebar from './DesktopSidebar.vue'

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
const titlebarActionsPlacement = computed(() =>
  titlebarActions.value.some((action) => action.placement === 'right') ? 'right' : 'center',
)
const titlebarActionsIconOnly = computed(() =>
  titlebarActions.value.length > 0 && titlebarActions.value.every((action) => action.iconOnly && action.icon),
)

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
      class="titlebar flex h-[var(--desktop-titlebar-height)] shrink-0 items-center border-b border-[var(--desktop-border)] px-3.5"
      style="-webkit-app-region: drag"
    >
      <div
        v-if="isMac"
        class="w-[76px] shrink-0"
        style="-webkit-app-region: no-drag"
      />

      <div class="desktop-titlebar-brand flex min-w-0 max-w-[320px] flex-[0_1_320px] items-center gap-2">
        <span class="desktop-titlebar-badge">
          Soul
        </span>
        <div
          class="desktop-titlebar-tools flex shrink-0 items-center gap-2"
          style="-webkit-app-region: no-drag"
        >
          <NTooltip trigger="hover">
            <template #trigger>
              <NButton
                size="small"
                quaternary
                circle
                aria-label="命令面板"
                @click="openCommandPalette"
              >
                <template #icon>
                  <DesktopIcon name="command" :size="20" />
                </template>
              </NButton>
            </template>
            命令面板
          </NTooltip>
          <NTooltip trigger="hover">
            <template #trigger>
              <NButton
                size="small"
                quaternary
                circle
                aria-label="快速打开"
                @click="openQuickOpen"
              >
                <template #icon>
                  <DesktopIcon name="quick-open" :size="20" />
                </template>
              </NButton>
            </template>
            快速打开
          </NTooltip>
          <NTooltip trigger="hover">
            <template #trigger>
              <NButton
                size="small"
                quaternary
                circle
                aria-label="快捷键"
                @click="openShortcutHelp"
              >
                <template #icon>
                  <DesktopIcon name="keyboard" :size="20" />
                </template>
              </NButton>
            </template>
            快捷键
          </NTooltip>
        </div>
      </div>

      <div
        class="desktop-titlebar-actions-shell mx-1 flex min-w-0 flex-1 items-center"
        :class="titlebarActionsPlacement === 'right' ? 'justify-end' : 'justify-center'"
        style="-webkit-app-region: drag"
      >
        <div
          v-if="titlebarActions.length"
          class="desktop-titlebar-actions desktop-scrollbar flex max-w-[860px] min-w-0 items-center gap-1.5 overflow-x-auto"
          :class="[
            titlebarActionsPlacement === 'right' ? 'flex-none justify-end' : 'flex-1 justify-center',
            titlebarActionsIconOnly ? 'desktop-titlebar-actions--icon-only' : '',
          ]"
        >
          <template v-for="action in titlebarActions" :key="action.id">
            <NTooltip v-if="action.iconOnly && action.icon" trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="wc-btn wc-btn-feedback desktop-titlebar-icon-action"
                  :aria-label="action.label"
                  :aria-pressed="action.emphasis === 'primary'"
                  :disabled="action.disabled"
                  style="-webkit-app-region: no-drag"
                  @click="action.onClick"
                >
                  <DesktopIcon :name="action.icon" :size="20" />
                </button>
              </template>
              {{ action.label }}
            </NTooltip>
            <NButton
              v-else
              size="small"
              :type="action.emphasis === 'primary' ? 'primary' : action.emphasis === 'danger' ? 'error' : undefined"
              :tertiary="action.emphasis !== 'primary'"
              :strong="action.emphasis === 'primary'"
              :loading="action.loading"
              :disabled="action.disabled"
              style="-webkit-app-region: no-drag"
              @click="action.onClick"
            >
              <template v-if="action.icon" #icon>
                <DesktopIcon :name="action.icon" :size="20" />
              </template>
              {{ action.label }}
            </NButton>
          </template>
        </div>
      </div>
      <NTooltip trigger="hover">
          <template #trigger>
            <button
              type="button"
              class="wc-btn wc-btn-feedback"
              style="app-region:no-drag"
              aria-label="建议反馈"
              @click="openFeedbackForm"
            >
              <DesktopIcon name="feedback" :size="20" />
            </button>
          </template>
          建议反馈
        </NTooltip>
      <div
        class="flex shrink-0 items-center gap-1 "
        style="-webkit-app-region: no-drag"
      >
        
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
              class="wc-btn  ml-2"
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
              class="wc-btn wc-btn-close  ml-2"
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
          fullBleed ? '' : 'px-[var(--desktop-page-gutter)] pb-[var(--desktop-page-gutter)] pt-3',
        ]"
      >
        <div class="desktop-shell-stage min-h-0 min-w-0 flex-1 w-full" style="height: 600px;">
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

.desktop-titlebar-actions {
  border: 1px solid var(--desktop-border);
  border-radius: 10px;
  padding: 4px;
  background: var(--desktop-panel);
}

.desktop-titlebar-actions--icon-only {
  border: 0;
  border-radius: 0;
  padding: 0;
  background: transparent;
}

.desktop-titlebar-actions :deep(.n-button) {
  --n-height: 28px;
  --n-border-radius: 8px;
  box-shadow: none;
}

.desktop-titlebar-tools :deep(.n-button) {
  --n-height: 28px;
  --n-border-radius: 8px;
  box-shadow: none;
}

.desktop-shell-main {
  position: relative;
  isolation: isolate;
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

.wc-btn-feedback {
  border-color: transparent;
  opacity: 0.74;
}

.wc-btn-feedback:hover {
  opacity: 1;
}

.desktop-titlebar-icon-action[aria-pressed='true'] {
  opacity: 0.9;
}

.desktop-titlebar-icon-action:disabled {
  opacity: 0.38;
  cursor: not-allowed;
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
