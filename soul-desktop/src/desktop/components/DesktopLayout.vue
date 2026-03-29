<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, provide, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NDropdown, NTag, NTooltip, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import { useDesktopCommands } from '../commands/command-context'
import {
  DesktopLayoutChromeContextKey,
  type DesktopTitlebarWorkspaceSummary,
} from '../layout/context'
import {
  createDesktopUploadDisplayRegistry,
  DesktopUploadDisplayContextKey,
} from '../layout/upload-display.mjs'
import {
  DesktopTitlebarContextKey,
  type DesktopTitlebarAction,
} from '../titlebar'
import type { DesktopIconName } from './desktop-icon-names'
import { normalizeSafeExternalUrl } from '../../../shared/external-links.mjs'
import type { DesktopWorkspace } from '../types'
import {
  buildRemoteWorkspaceToolActions,
  buildWorkspaceModeActions,
} from '../workspace/titlebar-actions'
import { getActiveOpenedWorkspaceId } from '../workspace/use-workspace-switcher'
import DesktopIcon from './DesktopIcon.vue'
import DesktopInlineUploadBar from './DesktopInlineUploadBar.vue'

const route = useRoute()
const router = useRouter()
const desktopCommands = useDesktopCommands()
const message = useMessage()
const hideSidebar = computed(() => Boolean(route.meta.hideSidebar))
const fullBleed = computed(() => Boolean(route.meta.fullBleed))
const lockMainScroll = computed(() =>
  route.matched.some((record) => Boolean(record.meta.contentOverflowHidden)),
)
const titlebarActions = shallowRef<DesktopTitlebarAction[]>([])
const uploadDisplay = createDesktopUploadDisplayRegistry()
const currentUploadDisplay = computed(() => uploadDisplay.current.value)
const globalTitlebarWorkspace = ref<DesktopWorkspace | null>(null)
const globalRemoteToolWorkspace = ref<DesktopWorkspace | null>(null)
const globalWorkspaceModeWorkspaceId = ref<string | null>(null)
let globalWorkspaceModeResolveToken = 0
const sidebarCollapsed = ref(true)
const sidebarStorageKey = 'soul-desktop.sidebar-collapsed'
const titlebarWorkspaceSummary = shallowRef<DesktopTitlebarWorkspaceSummary | null>(null)
const feedbackFormUrl = normalizeSafeExternalUrl(
  'https://alidocs.dingtalk.com/notable/share/form/v01J9LnW6j6Q7MEZlvD_2vM99EP_ciphHVL',
)

const isMac = (window as any).desktop?.env?.platform === 'darwin'
const globalWorkspaceModeActions = computed(() =>
  buildWorkspaceModeActions(
    globalTitlebarWorkspace.value || globalWorkspaceModeWorkspaceId.value,
    route.name ? String(route.name) : null,
    String(route.query.mode || ''),
    router,
  ),
)
const globalRightTitlebarActions = computed(() =>
  buildRemoteWorkspaceToolActions(
    globalRemoteToolWorkspace.value,
    route.name ? String(route.name) : null,
    router,
  ),
)
const centerTitlebarActions = computed(() =>
  [
    ...globalWorkspaceModeActions.value,
    ...titlebarActions.value.filter(
      (action) =>
        action.placement !== 'right'
        && !globalWorkspaceModeActions.value.some((globalAction) => globalAction.id === action.id),
    ),
  ],
)
const rightTitlebarActions = computed(() =>
  [
    ...globalRightTitlebarActions.value,
    ...titlebarActions.value.filter(
      (action) =>
        action.placement === 'right'
        && !globalRightTitlebarActions.value.some((globalAction) => globalAction.id === action.id),
    ),
  ],
)
type TitlebarMenuOption = {
  key: string
  label?: string
  disabled?: boolean
  type?: 'divider'
}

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

function formatTitlebarActionMenuLabel(action: DesktopTitlebarAction) {
  if (action.loading) return `${action.label}（处理中）`
  if (action.emphasis === 'primary') return `${action.label}（当前）`
  return action.label
}

const titlebarMenuOptions = computed<TitlebarMenuOption[]>(() => {
  const actionOptions: TitlebarMenuOption[] = rightTitlebarActions.value.map((action) => ({
    key: `action:${action.id}`,
    label: formatTitlebarActionMenuLabel(action),
    disabled: Boolean(action.disabled || action.loading),
  }))
  if (globalRemoteToolWorkspace.value) {
    const remoteSkillsOption: TitlebarMenuOption = {
      key: 'remote-skills',
      label: route.name === 'DesktopWorkspaceSkills' ? '技能中心（当前）' : '技能中心',
    }
    const runtimeActionIndex = actionOptions.findIndex(
      (option) => option.key === 'action:workspace-remote-runtime',
    )
    if (runtimeActionIndex >= 0) {
      actionOptions.splice(runtimeActionIndex, 0, remoteSkillsOption)
    } else {
      actionOptions.push(remoteSkillsOption)
    }
  }
  const toolOptions: TitlebarMenuOption[] = [
    { key: 'command-palette', label: '命令面板' },
    { key: 'quick-open', label: '快速打开' },
    { key: 'shortcut-help', label: '快捷键' },
    { key: 'settings', label: '设置' },
    { key: 'feedback', label: '反馈' },
  ]
  return actionOptions.length
    ? [...actionOptions, { key: 'divider-tools', type: 'divider' }, ...toolOptions]
    : toolOptions
})

async function handleTitlebarMenuSelect(selectedKey: string | number) {
  const key = String(selectedKey || '')
  if (key.startsWith('action:')) {
    const actionId = key.slice('action:'.length)
    const action = rightTitlebarActions.value.find((item) => item.id === actionId)
    if (!action || action.disabled || action.loading) return
    void action.onClick()
    return
  }
  if (key === 'remote-skills') {
    const targetWorkspaceId = await resolveRemoteSkillsWorkspaceId()
    if (!targetWorkspaceId) return
    void router.push(`/desktop/workspaces/${targetWorkspaceId}/skills`)
    return
  }
  if (key === 'command-palette') {
    openCommandPalette()
    return
  }
  if (key === 'quick-open') {
    openQuickOpen()
    return
  }
  if (key === 'shortcut-help') {
    openShortcutHelp()
    return
  }
  if (key === 'settings') {
    void router.push('/desktop/settings')
    return
  }
  if (key === 'feedback') {
    void openFeedbackForm()
  }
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

function isRemoteToolWorkspaceCandidate(
  workspace: DesktopWorkspace | null | undefined,
): workspace is DesktopWorkspace {
  return Boolean(workspace && workspace.workspaceType === 'remote_shell')
}

async function resolveRemoteSkillsWorkspaceId() {
  const routeWorkspaceId = typeof route.params.workspaceId === 'string' ? route.params.workspaceId.trim() : ''
  if (routeWorkspaceId) {
    const routeWorkspace = await desktopApi.workspaces.get(routeWorkspaceId).catch(() => null)
    if (isRemoteToolWorkspaceCandidate(routeWorkspace)) {
      return routeWorkspace.workspaceId
    }
  }
  return globalRemoteToolWorkspace.value?.workspaceId || null
}

async function resolveGlobalWorkspaceTargets() {
  const currentToken = ++globalWorkspaceModeResolveToken
  const candidateIds = new Set<string>()
  const routeWorkspaceId =
    typeof route.params.workspaceId === 'string' ? route.params.workspaceId.trim() : ''
  if (routeWorkspaceId) {
    candidateIds.add(routeWorkspaceId)
  }
  const activeWorkspaceId = getActiveOpenedWorkspaceId()
  if (activeWorkspaceId) {
    candidateIds.add(activeWorkspaceId)
  }
  try {
    const launchState = await desktopApi.app.getLaunchState()
    if (launchState.lastOpenedWorkspaceId) {
      candidateIds.add(String(launchState.lastOpenedWorkspaceId).trim())
    }
  } catch {
    // Ignore launch state failures and fall back to recent workspaces.
  }

  let modeWorkspace: DesktopWorkspace | null = null
  let remoteWorkspace: DesktopWorkspace | null = null

  const considerWorkspace = (workspace: DesktopWorkspace | null | undefined) => {
    if (!workspace?.workspaceId) return
    if (!modeWorkspace) {
      modeWorkspace = workspace
    }
    if (!remoteWorkspace && isRemoteToolWorkspaceCandidate(workspace)) {
      remoteWorkspace = workspace
    }
  }

  for (const candidateId of candidateIds) {
    if (!candidateId) continue
    const workspace = await desktopApi.workspaces.get(candidateId).catch(() => null)
    if (currentToken !== globalWorkspaceModeResolveToken) {
      return
    }
    considerWorkspace(workspace)
    if (modeWorkspace && remoteWorkspace) {
      break
    }
  }

  if (!modeWorkspace || !remoteWorkspace) {
    try {
      const recentWorkspaces = await desktopApi.workspaces.listRecent(12)
      if (currentToken !== globalWorkspaceModeResolveToken) {
        return
      }
      for (const workspace of recentWorkspaces) {
        considerWorkspace(workspace)
        if (modeWorkspace && remoteWorkspace) {
          break
        }
      }
    } catch {
      // Ignore recent workspace failures and fall back to the full list.
    }
  }

  if (!modeWorkspace || !remoteWorkspace) {
    try {
      const workspaces = await desktopApi.workspaces.list()
      if (currentToken !== globalWorkspaceModeResolveToken) {
        return
      }
      for (const workspace of workspaces) {
        considerWorkspace(workspace)
        if (modeWorkspace && remoteWorkspace) {
          break
        }
      }
    } catch {
      // Ignore workspace listing failures and fall through to null state.
    }
  }

  if (currentToken !== globalWorkspaceModeResolveToken) {
    return
  }

  const resolvedModeWorkspaceId =
    modeWorkspace && typeof (modeWorkspace as DesktopWorkspace).workspaceId === 'string'
      ? (modeWorkspace as DesktopWorkspace).workspaceId
      : null

  globalTitlebarWorkspace.value = modeWorkspace
  globalRemoteToolWorkspace.value = remoteWorkspace
  globalWorkspaceModeWorkspaceId.value = resolvedModeWorkspaceId
}

function refreshGlobalWorkspaceModeWorkspaceId() {
  void resolveGlobalWorkspaceTargets()
}

provide(DesktopTitlebarContextKey, {
  actions: titlebarActions,
  setActions: setTitlebarActions,
  clearActions: clearTitlebarActions,
})

provide(DesktopUploadDisplayContextKey, uploadDisplay)

provide(DesktopLayoutChromeContextKey, {
  sidebarCollapsed,
  toggleSidebar,
  titlebarWorkspaceSummary,
  setTitlebarWorkspaceSummary: (summary) => {
    titlebarWorkspaceSummary.value = summary
  },
})

onMounted(() => {
  const stored = window.localStorage.getItem(sidebarStorageKey)
  if (stored === 'true' || stored === 'false') {
    sidebarCollapsed.value = stored === 'true'
  }
  desktopCommands.setSidebarToggle(toggleSidebar)
  window.addEventListener('desktop:workspaces-updated', refreshGlobalWorkspaceModeWorkspaceId)
  refreshGlobalWorkspaceModeWorkspaceId()
})

onBeforeUnmount(() => {
  desktopCommands.setSidebarToggle(null)
  window.removeEventListener('desktop:workspaces-updated', refreshGlobalWorkspaceModeWorkspaceId)
})

watch(sidebarCollapsed, (value) => {
  window.localStorage.setItem(sidebarStorageKey, String(value))
  desktopCommands.setSidebarCollapsed(value)
}, { immediate: true })

watch(
  () => route.fullPath,
  () => {
    refreshGlobalWorkspaceModeWorkspaceId()
  },
  { immediate: true },
)
</script>

<template>
  <div class="desktop-shell flex h-screen flex-col overflow-hidden bg-transparent text-[var(--desktop-text)]">
    <div
      class="titlebar flex h-[var(--desktop-titlebar-height)] shrink-0 items-center border-b border-[var(--desktop-border)] px-3"
      style="-webkit-app-region: drag"
    >
      <div
        v-if="isMac"
        class="w-[76px] shrink-0"
        style="-webkit-app-region: no-drag"
      />

      <div
        v-if="titlebarWorkspaceSummary"
        class="desktop-titlebar-leading-shell flex min-w-0 items-center gap-1.5 px-1"
        style="-webkit-app-region: no-drag"
      >
        <div
          class="desktop-titlebar-workspace-name min-w-0 shrink overflow-hidden text-[12px] font-semibold text-[var(--desktop-text)]"
          :title="titlebarWorkspaceSummary.workspaceName"
        >
          {{ titlebarWorkspaceSummary.workspaceName }}
        </div>
        <NTag
          size="tiny"
          :type="titlebarWorkspaceSummary.connectionStatusType"
          :bordered="false"
        >
          {{ titlebarWorkspaceSummary.connectionStatus }}
        </NTag>
      </div>

      <div
        class="desktop-titlebar-actions-shell"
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
              :title="action.label"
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
                <DesktopIcon v-else-if="resolveActionIcon(action)" :name="resolveActionIcon(action)!" :size="17" />
              </span>
            </button>
          </template>
        </div>
      </div>

      <div
        class="desktop-titlebar-right-shell flex shrink-0 items-center"
        style="-webkit-app-region: no-drag"
      >
        <NDropdown trigger="click" :options="titlebarMenuOptions" @select="handleTitlebarMenuSelect">
          <button
            type="button"
            class="desktop-titlebar-stack-button desktop-titlebar-stack-button--default"
            aria-label="标题栏功能菜单"
            title="标题栏功能菜单"
          >
            <span class="desktop-titlebar-stack-button__icon-shell">
              <DesktopIcon name="menu" :size="17" />
            </span>
          </button>
        </NDropdown>

        <div class="flex shrink-0 items-center gap-1">
          <template v-if="!isMac">
            <NTooltip trigger="hover">
              <template #trigger>
                <button type="button" class="wc-btn ml-1.5" aria-label="Minimize" @click="minimizeWindow">
                  <DesktopIcon name="minus" :size="18" />
                </button>
              </template>
              Minimize
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="wc-btn ml-1.5"
                  aria-label="Maximize or Restore"
                  @click="toggleMaximizeWindow"
                >
                  <DesktopIcon name="maximize" :size="18" />
                </button>
              </template>
              Maximize or Restore
            </NTooltip>
            <NTooltip trigger="hover">
              <template #trigger>
                <button
                  type="button"
                  class="wc-btn wc-btn-close ml-1.5"
                  aria-label="Close"
                  @click="closeWindow"
                >
                  <DesktopIcon name="close" :size="18" />
                </button>
              </template>
              Close
            </NTooltip>
          </template>
        </div>
      </div>
    </div>

    <div class="desktop-global-upload-host">
      <DesktopInlineUploadBar
        class="desktop-global-upload-ribbon"
        :visible="Boolean(currentUploadDisplay?.visible)"
        :progress="currentUploadDisplay?.progress ?? 0"
        :finalizing="Boolean(currentUploadDisplay?.finalizing)"
        :disabled="Boolean(currentUploadDisplay?.disabled)"
        @cancel="uploadDisplay.cancelCurrent()"
      />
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
  position: relative;
  background: var(--desktop-titlebar-bg);
  box-shadow: inset 0 -1px 0 var(--desktop-titlebar-border);
}

.desktop-titlebar-actions {
  gap: 5px;
  border: none;
  border-radius: 0;
  padding: 0;
  background: transparent;
}

.desktop-titlebar-leading-shell {
  flex: 1 1 auto;
  max-width: min(38vw, 430px);
  position: relative;
  z-index: 1;
}

.desktop-titlebar-workspace-name {
  white-space: nowrap;
  text-overflow: ellipsis;
}

.desktop-titlebar-actions-shell {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  padding-inline: clamp(120px, 22vw, 320px);
  pointer-events: none;
}

.desktop-titlebar-actions-shell .desktop-titlebar-actions {
  pointer-events: auto;
}

.desktop-shell-main {
  position: relative;
  isolation: isolate;
}

.desktop-global-upload-host {
  position: absolute;
  inset-inline: 0;
  top: var(--desktop-titlebar-height);
  height: 0;
  z-index: 3;
  pointer-events: none;
}

.desktop-global-upload-ribbon {
  width: 100%;
  transform: translateY(-50%);
  pointer-events: auto;
}

.desktop-titlebar-right-shell {
  margin-left: auto;
  min-width: 0;
  gap: 5px;
  position: relative;
  z-index: 1;
}

.desktop-titlebar-tools {
  gap: 5px;
}

.desktop-titlebar-stack-button {
  display: inline-flex;
  min-width: 30px;
  width: 30px;
  min-height: 30px;
  height: 30px;
  align-items: center;
  justify-content: center;
  gap: 0;
  border: 1px solid transparent;
  border-radius: 10px;
  padding: 0;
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
  width: 24px;
  height: 24px;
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
