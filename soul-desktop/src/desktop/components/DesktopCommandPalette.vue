<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NEmpty, NInput, NModal, NSpin, NTag } from 'naive-ui'

import { desktopApi } from '../api/desktop'
import {
  DESKTOP_SKILLS_SEARCH_REQUEST,
  DESKTOP_WORKSPACE_SESSION_REQUEST,
  dispatchDesktopCommandEvent,
  type DesktopSkillsSearchRequestDetail,
  type DesktopWorkspaceSessionRequestDetail,
} from '../commands/command-events'
import { useDesktopCommands } from '../commands/command-context'
import { formatShortcutLabel } from '../commands/keymap'
import type { DesktopCommandPaletteMode } from '../commands/command-types'
import type { DesktopSession, DesktopWorkspace } from '../types'
import { matchesRemoteWorkspaceSession } from '../utils/remote-workspace.mjs'

type PaletteItemKind = 'command' | 'route' | 'workspace' | 'session' | 'search' | 'help'

interface PaletteItem {
  key: string
  kind: PaletteItemKind
  title: string
  subtitle: string
  badge: string
  shortcut?: string
  disabled?: boolean
  keepPaletteOpen?: boolean
  action?: () => Promise<void> | void
}

const commandService = useDesktopCommands()
const route = useRoute()
const router = useRouter()

const searchInputRef = ref<{ focus: () => void } | null>(null)
const query = ref('')
const activeIndex = ref(0)
const quickOpenLoading = ref(false)
const recentWorkspaces = ref<DesktopWorkspace[]>([])
const recentSessions = ref<DesktopSession[]>([])
const pendingSkillsSearchStorageKey = 'soul-desktop.skills.pending-search-query'

const modeTitle: Record<DesktopCommandPaletteMode, string> = {
  commands: '命令面板',
  'quick-open': '快速打开',
  search: '搜索入口',
  help: '快捷键帮助',
}

const modeDescription: Record<DesktopCommandPaletteMode, string> = {
  commands: '输入命令名称，快速执行桌面动作',
  'quick-open': '输入页面、工作区或最近任务名称',
  search: '当前首版把搜索入口落到技能中心和导航跳转',
  help: '查看已注册命令和预设快捷键',
}

const routeItems = computed<PaletteItem[]>(() => [
  {
    key: 'route-home',
    kind: 'route',
    title: '首页',
    subtitle: 'Soul Desktop 工作台首页',
    badge: '页面',
    action: async () => {
      await router.push('/desktop/home')
    },
  },
  {
    key: 'route-workspaces',
    kind: 'route',
    title: '工作区',
    subtitle: '远程工作区、申请与实例列表',
    badge: '页面',
    action: async () => {
      await router.push('/desktop/workspaces')
    },
  },
  {
    key: 'route-skills',
    kind: 'route',
    title: '技能中心',
    subtitle: '查看当前实例可发现的运行时技能和启用状态',
    badge: '页面',
    action: async () => {
      await router.push('/desktop/skills')
    },
  },
  {
    key: 'route-settings',
    kind: 'route',
    title: '设置',
    subtitle: '桌面配置、账号与诊断信息',
    badge: '页面',
    shortcut: formatShortcutLabel('Mod+,', commandService.getExecutionContext().platform),
    action: async () => {
      await router.push('/desktop/settings')
    },
  },
])

const commandItems = computed<PaletteItem[]>(() =>
  commandService.commands.value.map((command) => ({
    key: command.id,
    kind: commandService.palette.mode === 'help' ? 'help' : 'command',
    title: command.title,
    subtitle: command.description || command.id,
    badge: command.scope === 'workspace' ? '工作区' : command.scope === 'route' ? '页面' : '全局',
    shortcut: command.shortcuts.length
      ? command.shortcuts
          .map((shortcut) => formatShortcutLabel(shortcut, commandService.getExecutionContext().platform))
          .join(' / ')
      : undefined,
    disabled: !commandService.canExecuteCommand(command.id, { isTextInput: false }),
    keepPaletteOpen: [
      'app.open-command-palette',
      'app.open-quick-open',
      'app.open-search-entry',
      'app.show-shortcut-help',
    ].includes(command.id),
    action: async () => {
      await commandService.executeCommand(command.id, { isTextInput: false })
    },
  })),
)

const workspaceItems = computed<PaletteItem[]>(() =>
  recentWorkspaces.value.map((workspace) => ({
    key: `workspace-${workspace.workspaceId}`,
    kind: 'workspace',
    title: workspace.name,
    subtitle: workspace.remoteInstanceId
      ? `远程实例 · ${workspace.remoteInstanceId}`
      : workspace.localRootPath || '本地工作区',
    badge: '工作区',
    action: async () => {
      await router.push(`/desktop/workspaces/${workspace.workspaceId}`)
    },
  })),
)

const sessionItems = computed<PaletteItem[]>(() =>
  recentSessions.value.map((session) => ({
    key: `session-${session.sessionId}`,
    kind: 'session',
    title: session.title || `任务 ${session.sessionId.slice(0, 8)}`,
    subtitle: `最近任务 · ${session.updatedAt || session.createdAt || '无时间'}`,
    badge: '任务',
    action: async () => {
      const workspaceId = typeof route.params.workspaceId === 'string' ? route.params.workspaceId : ''
      if (!workspaceId) return
      await desktopApi.workspaceView.updateState(workspaceId, {
        lastSessionId: session.sessionId,
        updatedAt: new Date().toISOString(),
      })
      await router.push(`/desktop/workspaces/${workspaceId}`)
      window.setTimeout(() => {
        dispatchDesktopCommandEvent<DesktopWorkspaceSessionRequestDetail>(
          DESKTOP_WORKSPACE_SESSION_REQUEST,
          { workspaceId, sessionId: session.sessionId },
        )
      }, 60)
    },
  })),
)

const searchItems = computed<PaletteItem[]>(() => {
  const normalizedQuery = query.value.trim()
  return [
    {
      key: 'search-skills',
      kind: 'search',
      title: normalizedQuery ? `搜索技能中心：${normalizedQuery}` : '打开技能中心搜索',
      subtitle: normalizedQuery
        ? '打开技能中心并把关键词写入搜索框'
        : '当前首版搜索入口优先落到技能中心',
      badge: '搜索',
      action: async () => {
        try {
          window.sessionStorage.setItem(pendingSkillsSearchStorageKey, normalizedQuery)
        } catch {
          // Ignore sessionStorage failures.
        }
        await router.push('/desktop/skills')
        window.setTimeout(() => {
          dispatchDesktopCommandEvent<DesktopSkillsSearchRequestDetail>(
            DESKTOP_SKILLS_SEARCH_REQUEST,
            { query: normalizedQuery },
          )
        }, 60)
      },
    },
    {
      key: 'search-workspaces',
      kind: 'search',
      title: normalizedQuery ? `打开工作区列表：${normalizedQuery}` : '打开工作区列表',
      subtitle: '工作区全文搜索尚未接入，本阶段先提供导航入口',
      badge: '导航',
      action: async () => {
        await router.push('/desktop/workspaces')
      },
    },
    {
      key: 'search-help',
      kind: 'search',
      title: '查看快捷键帮助',
      subtitle: '查看当前已启用的命令和快捷键',
      badge: '帮助',
      action: () => {
        commandService.openPalette('help', normalizedQuery)
      },
    },
  ]
})

const helpOverviewTips = computed(() => {
  const platform = commandService.getExecutionContext().platform
  return [
    {
      key: 'commands',
      label: '命令面板',
      shortcut: [
        formatShortcutLabel('Mod+Shift+P', platform),
        formatShortcutLabel('Mod+K', platform),
      ].join(' / '),
    },
    {
      key: 'quick-open',
      label: '快速打开',
      shortcut: formatShortcutLabel('Mod+P', platform),
    },
    {
      key: 'search',
      label: '搜索入口',
      shortcut: formatShortcutLabel('Mod+Shift+F', platform),
    },
    {
      key: 'settings',
      label: '设置',
      shortcut: formatShortcutLabel('Mod+,', platform),
    },
  ]
})

const currentItems = computed<PaletteItem[]>(() => {
  const normalizedQuery = query.value.trim().toLowerCase()
  const items =
    commandService.palette.mode === 'quick-open'
      ? [...routeItems.value, ...workspaceItems.value, ...sessionItems.value]
      : commandService.palette.mode === 'search'
        ? searchItems.value
        : commandService.palette.mode === 'help'
          ? commandItems.value.filter((item) => item.shortcut)
          : commandItems.value

  if (!normalizedQuery) {
    return items
  }

  return items.filter((item) =>
    [item.title, item.subtitle, item.badge, item.shortcut || '']
      .join(' ')
      .toLowerCase()
      .includes(normalizedQuery),
  )
})

const activeItem = computed(() => currentItems.value[activeIndex.value] || null)

async function loadQuickOpenTargets() {
  if (!commandService.palette.open || commandService.palette.mode !== 'quick-open') return
  quickOpenLoading.value = true
  try {
    const workspaceId = typeof route.params.workspaceId === 'string' ? route.params.workspaceId : ''
    const [workspaces, sessions, settings, cloudSession] = await Promise.all([
      desktopApi.workspaces.listRecent(10),
      workspaceId ? desktopApi.sessions.list(workspaceId) : Promise.resolve([]),
      desktopApi.settings.get(),
      desktopApi.cloud.getSession().catch(() => ({ loggedIn: false, serverUrl: '', status: 'disconnected' as const, user: null })),
    ])
    const remoteSessionScope = {
      serverOrigin: (cloudSession.loggedIn ? cloudSession.serverUrl : settings.account?.serverUrl) || '',
      accountId: cloudSession.loggedIn ? cloudSession.user?.id || '' : '',
    }
    recentWorkspaces.value = workspaces.filter(
      (workspace) =>
        workspace.workspaceType !== 'remote_shell' || matchesRemoteWorkspaceSession(workspace, remoteSessionScope),
    )
    recentSessions.value = [...sessions]
      .sort((left, right) => (right.updatedAt || '').localeCompare(left.updatedAt || ''))
      .slice(0, 8)
  } finally {
    quickOpenLoading.value = false
  }
}

function closePalette() {
  commandService.closePalette()
}

async function activateItem(item: PaletteItem | null) {
  if (!item || item.disabled || !item.action) return
  const previousMode = commandService.palette.mode
  const wasOpen = commandService.palette.open
  await item.action()
  const paletteTransitioned =
    commandService.palette.open
    && (commandService.palette.mode !== previousMode || !wasOpen || item.keepPaletteOpen)
  if (!paletteTransitioned) {
    closePalette()
  }
}

function moveActiveIndex(offset: number) {
  if (!currentItems.value.length) {
    activeIndex.value = 0
    return
  }
  const nextIndex = (activeIndex.value + offset + currentItems.value.length) % currentItems.value.length
  activeIndex.value = nextIndex
}

function handleSearchKeydown(event: KeyboardEvent) {
  if (event.key === 'ArrowDown') {
    event.preventDefault()
    moveActiveIndex(1)
    return
  }
  if (event.key === 'ArrowUp') {
    event.preventDefault()
    moveActiveIndex(-1)
    return
  }
  if (event.key === 'Enter') {
    event.preventDefault()
    void activateItem(activeItem.value)
    return
  }
  if (event.key === 'Escape') {
    event.preventDefault()
    closePalette()
  }
}

watch(
  () => [commandService.palette.open, commandService.palette.mode, route.fullPath] as const,
  ([open, mode]) => {
    if (!open) {
      query.value = ''
      activeIndex.value = 0
      return
    }
    query.value = commandService.palette.query
    activeIndex.value = 0
    if (mode === 'quick-open') {
      void loadQuickOpenTargets()
    } else {
      recentWorkspaces.value = []
      recentSessions.value = []
      quickOpenLoading.value = false
    }
    nextTick(() => {
      searchInputRef.value?.focus()
    })
  },
  { immediate: true },
)

watch(query, (value) => {
  commandService.setPaletteQuery(value)
})

watch(
  () => currentItems.value.length,
  () => {
    activeIndex.value = 0
  },
)
</script>

<template>
  <NModal
    :show="commandService.palette.open"
    :mask-closable="true"
    :trap-focus="true"
    :auto-focus="false"
    @update:show="(value) => { if (!value) closePalette() }"
  >
    <div class="command-palette-shell">
      <div class="command-palette-header">
        <div>
          <div class="command-palette-kicker">Soul Desktop</div>
          <div class="command-palette-title">{{ modeTitle[commandService.palette.mode] }}</div>
        </div>
        <div class="command-palette-caption">
          {{ modeDescription[commandService.palette.mode] }}
        </div>
      </div>

      <div class="command-palette-search">
        <NInput
          ref="searchInputRef"
          v-model:value="query"
          size="large"
          clearable
          :placeholder="
            commandService.palette.mode === 'quick-open'
              ? '输入页面、工作区或任务名称'
              : commandService.palette.mode === 'search'
                ? '输入技能关键词'
                : commandService.palette.mode === 'help'
                  ? '过滤快捷键或命令名称'
                  : '输入命令名称或说明'
          "
          @keydown="handleSearchKeydown"
        />
      </div>

      <div v-if="commandService.palette.mode === 'help'" class="command-palette-help-strip">
        <div
          v-for="tip in helpOverviewTips"
          :key="tip.key"
          class="command-palette-help-chip"
        >
          <span>{{ tip.label }}</span>
          <span>{{ tip.shortcut }}</span>
        </div>
      </div>

      <div class="command-palette-body">
        <div v-if="quickOpenLoading" class="command-palette-loading">
          <NSpin size="small" />
          <span>正在加载最近工作区和最近任务</span>
        </div>

        <div v-else-if="!currentItems.length" class="command-palette-empty">
          <NEmpty description="当前没有匹配项" />
        </div>

        <div v-else class="command-palette-list desktop-scrollbar">
          <button
            v-for="(item, index) in currentItems"
            :key="item.key"
            type="button"
            class="command-palette-item"
            :class="index === activeIndex ? 'command-palette-item-active' : ''"
            :disabled="item.disabled"
            @mouseenter="activeIndex = index"
            @click="activateItem(item)"
          >
            <div class="command-palette-item-main">
              <div class="command-palette-item-topline">
                <div class="command-palette-item-title">{{ item.title }}</div>
                <NTag size="small" :bordered="false">{{ item.badge }}</NTag>
              </div>
              <div class="command-palette-item-subtitle">{{ item.subtitle }}</div>
            </div>
            <div v-if="item.shortcut" class="command-palette-item-shortcut">
              {{ item.shortcut }}
            </div>
          </button>
        </div>
      </div>
    </div>
  </NModal>
</template>

<style scoped>
.command-palette-shell {
  width: min(760px, calc(100vw - 32px));
  max-height: min(78vh, 760px);
  border: 1px solid rgba(255, 255, 255, 0.34);
  border-radius: 26px;
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--desktop-brand) 16%, transparent), transparent 34%),
    linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(246, 250, 248, 0.94));
  box-shadow:
    0 28px 80px rgba(15, 23, 42, 0.24),
    inset 0 1px 0 rgba(255, 255, 255, 0.7);
  backdrop-filter: blur(18px);
  overflow: hidden;
}

:root[data-desktop-theme='dark'] .command-palette-shell {
  border-color: rgba(148, 163, 184, 0.14);
  background:
    radial-gradient(circle at top right, color-mix(in srgb, var(--desktop-brand) 16%, transparent), transparent 34%),
    linear-gradient(180deg, rgba(12, 19, 31, 0.96), rgba(15, 23, 42, 0.94));
}

.command-palette-header {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  padding: 18px 20px 12px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.14);
}

.command-palette-kicker {
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: var(--desktop-soft);
}

.command-palette-title {
  margin-top: 6px;
  font-size: 20px;
  font-weight: 650;
  letter-spacing: -0.03em;
  color: var(--desktop-text);
}

.command-palette-caption {
  max-width: 280px;
  font-size: 12px;
  line-height: 1.7;
  color: var(--desktop-muted);
  text-align: right;
}

.command-palette-search {
  padding: 16px 20px 12px;
}

.command-palette-help-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding: 0 20px 14px;
}

.command-palette-help-chip {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  min-height: 36px;
  padding: 0 12px;
  border: 1px solid rgba(15, 23, 42, 0.08);
  border-radius: 999px;
  background: rgba(255, 255, 255, 0.7);
  color: rgba(51, 65, 85, 0.92);
  font-size: 12px;
  letter-spacing: 0.01em;
}

:root[data-desktop-theme='dark'] .command-palette-help-chip {
  border-color: rgba(148, 163, 184, 0.16);
  background: rgba(30, 41, 59, 0.88);
  color: rgba(226, 232, 240, 0.92);
}

.command-palette-body {
  min-height: 280px;
  max-height: calc(78vh - 120px);
}

.command-palette-loading,
.command-palette-empty {
  display: flex;
  min-height: 280px;
  align-items: center;
  justify-content: center;
  gap: 10px;
  padding: 24px;
  color: var(--desktop-muted);
}

.command-palette-list {
  display: flex;
  max-height: calc(78vh - 140px);
  flex-direction: column;
  gap: 8px;
  overflow-y: auto;
  padding: 0 12px 14px;
}

.command-palette-item {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 18px;
  border: 1px solid transparent;
  border-radius: 20px;
  padding: 14px 16px;
  text-align: left;
  background: rgba(255, 255, 255, 0.44);
  transition:
    border-color 0.18s ease,
    background 0.18s ease,
    transform 0.18s ease;
}

:root[data-desktop-theme='dark'] .command-palette-item {
  background: rgba(15, 23, 42, 0.46);
}

.command-palette-item:hover,
.command-palette-item-active {
  border-color: color-mix(in srgb, var(--desktop-brand) 18%, transparent);
  background: color-mix(in srgb, var(--desktop-brand) 8%, transparent);
  transform: translateY(-1px);
}

:root[data-desktop-theme='dark'] .command-palette-item:hover,
:root[data-desktop-theme='dark'] .command-palette-item-active {
  background: color-mix(in srgb, var(--desktop-brand) 12%, transparent);
}

.command-palette-item:disabled {
  opacity: 0.54;
  cursor: not-allowed;
}

.command-palette-item-main {
  min-width: 0;
  flex: 1;
}

.command-palette-item-topline {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.command-palette-item-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--desktop-text);
}

.command-palette-item-subtitle {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.6;
  color: var(--desktop-muted);
}

.command-palette-item-shortcut {
  flex-shrink: 0;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: var(--desktop-soft);
}
</style>
