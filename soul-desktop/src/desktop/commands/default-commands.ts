import { desktopApi } from '../api/desktop'
import {
  buildWorkspaceSwitchRouteTarget,
  getAdjacentOpenedWorkspace,
  getOpenedWorkspaceAt,
  getPreviousOpenedWorkspace,
  hasOpenedWorkspaces,
  hasPreviousOpenedWorkspace,
  removeOpenedWorkspace,
} from '../workspace/use-workspace-switcher'
import {
  DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST,
  dispatchDesktopCommandEvent,
} from './command-events'
import type { DesktopCommandDefinition, DesktopCommandExecutionContext } from './command-types'

const pendingRemoteWorkspaceRequestStorageKey = 'soul-desktop.workspaces.open-request'
const whenNotTextInput = ({ isTextInput }: { isTextInput: boolean }) => !isTextInput
const whenWorkspaceSwitcherReady = ({ paletteOpen }: DesktopCommandExecutionContext) => !paletteOpen
const alwaysAvailable = () => true

async function resolveWorkspaceSwitchTarget(
  workspaceId: string,
  attempts = 0,
) {
  const workspace = await desktopApi.workspaces.get(workspaceId).catch(() => null)
  if (workspace) {
    return workspace
  }
  removeOpenedWorkspace(workspaceId)
  if (attempts > 8) {
    return null
  }
  return null
}

async function navigateToWorkspaceSwitchTarget(
  context: DesktopCommandExecutionContext,
  workspaceId: string,
) {
  const workspace = await resolveWorkspaceSwitchTarget(workspaceId)
  if (!workspace) {
    return
  }
  await context.navigate(buildWorkspaceSwitchRouteTarget(context.currentRoute, workspace))
}

export const desktopFoundationCommands: DesktopCommandDefinition[] = [
  {
    id: 'app.open-settings',
    title: '打开设置',
    description: '打开桌面设置页',
    scope: 'global',
    defaultShortcut: 'Mod+,',
    when: whenNotTextInput,
    run: async ({ navigate }) => {
      await navigate('/desktop/settings')
    },
  },
  {
    id: 'app.open-command-palette',
    title: '打开命令面板',
    description: '查看并执行当前可用命令',
    scope: 'global',
    defaultShortcut: ['Mod+Shift+P', 'Mod+K'],
    when: whenNotTextInput,
    run: ({ openPalette }) => {
      openPalette('commands')
    },
  },
  {
    id: 'app.open-quick-open',
    title: '快速打开',
    description: '快速跳转页面、最近工作区和最近任务',
    scope: 'global',
    defaultShortcut: 'Mod+P',
    when: whenNotTextInput,
    run: ({ openPalette }) => {
      openPalette('quick-open')
    },
  },
  {
    id: 'app.open-search-entry',
    title: '打开搜索入口',
    description: '进入导航搜索和全局查找入口',
    scope: 'global',
    defaultShortcut: 'Mod+Shift+F',
    when: whenNotTextInput,
    run: ({ openPalette }) => {
      openPalette('search')
    },
  },
  {
    id: 'app.show-shortcut-help',
    title: '查看快捷键帮助',
    description: '查看当前桌面端已启用的快捷键',
    scope: 'global',
    when: whenNotTextInput,
    run: ({ openPalette }) => {
      openPalette('help')
    },
  },
  {
    id: 'app.close-window',
    title: '关闭窗口',
    description: '关闭当前 Soul Desktop 窗口并确认是否退出',
    scope: 'global',
    defaultShortcut: 'Mod+W',
    when: alwaysAvailable,
    run: async () => {
      await desktopApi.app.closeWindow()
    },
  },
  {
    id: 'app.go-workspaces',
    title: '打开工作区',
    description: '跳转到最近一次打开的远程工作区',
    scope: 'global',
    run: async ({ navigate }) => {
      await navigate('/desktop/workspaces')
    },
  },
  {
    id: 'app.request-remote-workspace',
    title: '新建工作区',
    description: '发起远程实例申请并创建新的远程工作区入口',
    scope: 'global',
    defaultShortcut: 'Mod+Shift+N',
    when: whenNotTextInput,
    run: async ({ navigate }) => {
      const session = await desktopApi.cloud.getSession().catch(() => null)
      if (!session?.loggedIn) {
        await navigate({ path: '/desktop/login', query: { redirect: '/desktop/workspaces?manage=1' } })
        return
      }
      try {
        window.sessionStorage.setItem(pendingRemoteWorkspaceRequestStorageKey, '1')
      } catch {
        // Ignore sessionStorage failures.
      }
      await navigate('/desktop/workspaces?manage=1')
      window.setTimeout(() => {
        dispatchDesktopCommandEvent(DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST, { source: 'command' })
      }, 60)
    },
  },
  {
    id: 'workspace.switch-next',
    title: '切换到下一个工作区',
    description: '按当前窗口的已打开顺序切换到下一个工作区',
    scope: 'global',
    defaultShortcut: 'Ctrl+Tab',
    when: ({ workspaceId, paletteOpen }) =>
      !paletteOpen && Boolean(workspaceId) && hasOpenedWorkspaces(2),
    run: async (context) => {
      const nextWorkspace = getAdjacentOpenedWorkspace(context.workspaceId, 1)
      if (!nextWorkspace) return
      await navigateToWorkspaceSwitchTarget(context, nextWorkspace.workspaceId)
    },
  },
  {
    id: 'workspace.switch-prev',
    title: '切换到上一个工作区',
    description: '按当前窗口的已打开顺序切换到上一个工作区',
    scope: 'global',
    defaultShortcut: 'Ctrl+Shift+Tab',
    when: ({ workspaceId, paletteOpen }) =>
      !paletteOpen && Boolean(workspaceId) && hasOpenedWorkspaces(2),
    run: async (context) => {
      const previousWorkspace = getAdjacentOpenedWorkspace(context.workspaceId, -1)
      if (!previousWorkspace) return
      await navigateToWorkspaceSwitchTarget(context, previousWorkspace.workspaceId)
    },
  },
  {
    id: 'workspace.switch-last',
    title: '切回上一个工作区',
    description: '在最近两个激活过的工作区之间快速切换',
    scope: 'global',
    defaultShortcut: 'Ctrl+`',
    when: ({ workspaceId, paletteOpen }) =>
      !paletteOpen && Boolean(workspaceId) && hasPreviousOpenedWorkspace(workspaceId),
    run: async (context) => {
      const previousWorkspace = getPreviousOpenedWorkspace(context.workspaceId)
      if (!previousWorkspace) return
      await navigateToWorkspaceSwitchTarget(context, previousWorkspace.workspaceId)
    },
  },
  ...Array.from({ length: 9 }, (_item, index) => ({
    id: `workspace.switch-to-index-${index + 1}`,
    title: `切换到工作区 ${index + 1}`,
    description: `跳转到当前窗口中第 ${index + 1} 个已打开工作区`,
    scope: 'global' as const,
    defaultShortcut: `Mod+Alt+${index + 1}`,
    when: ({ paletteOpen }: DesktopCommandExecutionContext) =>
      !paletteOpen && Boolean(getOpenedWorkspaceAt(index)),
    run: async (context: DesktopCommandExecutionContext) => {
      const targetWorkspace = getOpenedWorkspaceAt(index)
      if (!targetWorkspace) return
      await navigateToWorkspaceSwitchTarget(context, targetWorkspace.workspaceId)
    },
  })),
  {
    id: 'app.toggle-sidebar',
    title: '切换侧边栏',
    description: '展开或收起当前工作区侧栏',
    scope: 'route',
    defaultShortcut: 'Mod+B',
    when: ({ hideSidebar, isTextInput, toggleSidebar, workspaceId }) =>
      !hideSidebar && !isTextInput && Boolean(workspaceId) && typeof toggleSidebar === 'function',
    run: ({ toggleSidebar }) => {
      toggleSidebar?.()
    },
  },
]
