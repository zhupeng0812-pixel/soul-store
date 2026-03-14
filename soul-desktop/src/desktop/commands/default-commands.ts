import { desktopApi } from '../api/desktop'
import {
  DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST,
  dispatchDesktopCommandEvent,
} from './command-events'
import type { DesktopCommandDefinition } from './command-types'

const pendingRemoteWorkspaceRequestStorageKey = 'soul-desktop.workspaces.open-request'
const whenNotTextInput = ({ isTextInput }: { isTextInput: boolean }) => !isTextInput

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
    description: '进入技能搜索和全局查找入口',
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
    id: 'app.go-home',
    title: '打开首页',
    description: '跳转到桌面首页',
    scope: 'global',
    run: async ({ navigate }) => {
      await navigate('/desktop/home')
    },
  },
  {
    id: 'app.go-workspaces',
    title: '打开工作区列表',
    description: '跳转到远程工作区列表',
    scope: 'global',
    run: async ({ navigate }) => {
      await navigate('/desktop/workspaces')
    },
  },
  {
    id: 'app.go-skills',
    title: '打开技能中心',
    description: '跳转到当前实例技能中心',
    scope: 'global',
    run: async ({ navigate }) => {
      await navigate('/desktop/skills')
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
        await navigate({ path: '/desktop/login', query: { redirect: '/desktop/workspaces' } })
        return
      }
      try {
        window.sessionStorage.setItem(pendingRemoteWorkspaceRequestStorageKey, '1')
      } catch {
        // Ignore sessionStorage failures.
      }
      await navigate('/desktop/workspaces')
      window.setTimeout(() => {
        dispatchDesktopCommandEvent(DESKTOP_OPEN_REMOTE_WORKSPACE_REQUEST, { source: 'command' })
      }, 60)
    },
  },
  {
    id: 'app.toggle-sidebar',
    title: '切换侧边栏',
    description: '展开或收起导航侧边栏',
    scope: 'route',
    defaultShortcut: 'Mod+B',
    when: ({ hideSidebar, isTextInput, toggleSidebar }) =>
      !hideSidebar && !isTextInput && typeof toggleSidebar === 'function',
    run: ({ toggleSidebar }) => {
      toggleSidebar?.()
    },
  },
]
