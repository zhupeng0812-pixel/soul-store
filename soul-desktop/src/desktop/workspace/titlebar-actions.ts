import type { Router } from 'vue-router'

import type { DesktopTitlebarAction } from '../titlebar'
import type { DesktopWorkspace } from '../types'

export function buildWorkspaceModeActions(
  workspace: Pick<DesktopWorkspace, 'workspaceId'> | string | null | undefined,
  routeName: string | null | undefined,
  routeMode: string | null | undefined,
  router: Router,
): DesktopTitlebarAction[] {
  if (!workspace) {
    return []
  }

  const routeNameValue = String(routeName || '')
  const routeModeValue = String(routeMode || '')
  const workspaceId =
    typeof workspace === 'string' ? String(workspace || '').trim() : String(workspace.workspaceId || '').trim()
  if (!workspaceId) {
    return []
  }
  const basePath = `/desktop/workspaces/${workspaceId}`

  return [
    {
      id: 'workspace-mode-chat',
      label: '对话',
      icon: 'layout-single',
      placement: 'center',
      emphasis:
        routeNameValue === 'DesktopWorkspace' && routeModeValue !== 'split'
          ? 'primary'
          : 'default',
      onClick: () => {
        void router.push({
          path: basePath,
          query: { mode: 'chat' },
        })
      },
    },
    {
      id: 'workspace-mode-split',
      label: '协作',
      icon: 'layout-split',
      placement: 'center',
      emphasis:
        routeNameValue === 'DesktopWorkspace' && routeModeValue === 'split'
          ? 'primary'
          : 'default',
      onClick: () => {
        void router.push({
          path: basePath,
          query: { mode: 'split' },
        })
      },
    },
    {
      id: 'workspace-mode-file',
      label: '文件',
      icon: 'layout-browser',
      placement: 'center',
      emphasis: routeNameValue === 'DesktopWorkspaceFiles' ? 'primary' : 'default',
      onClick: () => {
        void router.push(`${basePath}/files`)
      },
    },
  ]
}

export function buildRemoteWorkspaceToolActions(
  workspace: DesktopWorkspace | null | undefined,
  routeName: string | null | undefined,
  router: Router,
): DesktopTitlebarAction[] {
  if (!workspace || workspace.workspaceType !== 'remote_shell') {
    return []
  }

  const routeNameValue = String(routeName || '')
  const basePath = `/desktop/workspaces/${workspace.workspaceId}`

  return [
    {
      id: 'workspace-remote-cron',
      label: '定时任务',
      icon: 'cron',
      placement: 'right',
      emphasis: routeNameValue === 'DesktopWorkspaceCron' ? 'primary' : 'default',
      onClick: () => {
        void router.push(`${basePath}/cron`)
      },
    },
    {
      id: 'workspace-remote-runtime',
      label: '运行时',
      icon: 'runtime',
      placement: 'right',
      emphasis: routeNameValue === 'DesktopWorkspaceRuntime' ? 'primary' : 'default',
      onClick: () => {
        void router.push(`${basePath}/runtime`)
      },
    },
  ]
}
