import { createRouter, createWebHashHistory } from 'vue-router'
import { desktopApi } from '../desktop/api/desktop'
import DesktopLayout from '../desktop/components/DesktopLayout.vue'
import {
  buildWorkspaceDefaultRouteTarget,
  getActiveOpenedWorkspaceId,
} from '../desktop/workspace/use-workspace-switcher'
import type { DesktopWorkspace } from '../desktop/types'

const defaultDesktopRoute = '/desktop/home'
const defaultDesktopLoginRoute = '/desktop/login'

async function resolveCloudSession() {
  try {
    return await desktopApi.cloud.getSession()
  } catch {
    return null
  }
}

function isRemoteWorkspaceCandidate(workspace: DesktopWorkspace | null): workspace is DesktopWorkspace {
  return Boolean(
    workspace
      && workspace.workspaceType === 'remote_shell'
      && workspace.remoteInstanceId,
  )
}

async function resolveDefaultWorkspaceEntry() {
  const candidateIds = new Set<string>()
  const activeWorkspaceId = getActiveOpenedWorkspaceId()
  if (activeWorkspaceId) {
    candidateIds.add(activeWorkspaceId)
  }

  try {
    const launchState = await desktopApi.app.getLaunchState()
    if (launchState.lastOpenedWorkspaceId) {
      candidateIds.add(launchState.lastOpenedWorkspaceId)
    }
  } catch {
    // Ignore launch state failures and fall back to recent workspaces.
  }

  for (const workspaceId of candidateIds) {
    const workspace = await desktopApi.workspaces.get(workspaceId).catch(() => null)
    if (isRemoteWorkspaceCandidate(workspace)) {
      return buildWorkspaceDefaultRouteTarget(workspace)
    }
  }

  try {
    const recentWorkspaces = await desktopApi.workspaces.listRecent(12)
    const fallbackWorkspace =
      recentWorkspaces.find((item) => isRemoteWorkspaceCandidate(item)) || null
    if (fallbackWorkspace) {
      return buildWorkspaceDefaultRouteTarget(fallbackWorkspace)
    }
  } catch {
    // Keep the management view as the final fallback.
  }

  return true
}

async function resolveDefaultWorkspaceToolEntry(tool: string) {
  const target = await resolveDefaultWorkspaceEntry()
  if (target === true) {
    return true
  }
  if (typeof target === 'string') {
    return `${target}/${tool.replace(/^\/+/, '')}`
  }
  return `${String(target.path || '').replace(/\/+$/, '')}/${tool.replace(/^\/+/, '')}`
}

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: '/',
      redirect: defaultDesktopRoute,
    },
    {
      path: '/desktop',
      component: DesktopLayout,
      children: [
        {
          path: '',
          redirect: defaultDesktopRoute,
        },
        {
          path: 'login',
          name: 'DesktopLogin',
          component: () => import('../desktop/views/DesktopLoginView.vue'),
          meta: {
            title: '云端登录',
            hideSidebar: true,
            fullBleed: true,
            allowLoggedOut: true,
          },
        },
        {
          path: 'home',
          name: 'DesktopHome',
          component: () => import('../desktop/views/DesktopHomeView.vue'),
          meta: { title: 'Soul Desktop' },
        },
        {
          path: 'workspaces',
          name: 'DesktopWorkspaces',
          component: () => import('../desktop/views/DesktopWorkspacesView.vue'),
          meta: { title: '工作区' },
          beforeEnter: async (to) => {
            if (to.query.manage === '1') {
              return true
            }
            return resolveDefaultWorkspaceEntry()
          },
        },
        {
          path: 'workspaces/:workspaceId',
          component: () => import('../desktop/views/DesktopWorkspaceView.vue'),
          meta: { title: '工作区', contentOverflowHidden: true },
          children: [
            {
              path: '',
              name: 'DesktopWorkspace',
              component: () => import('../desktop/views/DesktopWorkspaceWorkbenchView.vue'),
              meta: { title: '工作区协作' },
            },
            {
              path: 'files',
              name: 'DesktopWorkspaceFiles',
              component: () => import('../desktop/views/DesktopWorkspaceWorkbenchView.vue'),
              meta: { title: '工作区文件' },
            },
            {
              path: 'runtime',
              name: 'DesktopWorkspaceRuntime',
              component: () => import('../desktop/views/DesktopWorkspaceRuntimeView.vue'),
              meta: { title: '工作区运行时' },
            },
            {
              path: 'cron',
              name: 'DesktopWorkspaceCron',
              component: () => import('../desktop/views/DesktopCronView.vue'),
              meta: { title: '工作区定时任务' },
            },
            {
              path: 'skills',
              name: 'DesktopWorkspaceSkills',
              component: () => import('../desktop/views/DesktopSkillsView.vue'),
              meta: { title: '工作区技能中心' },
            },
          ],
        },
        {
          path: 'skills',
          name: 'DesktopSkills',
          redirect: '/desktop/workspaces',
          meta: { title: '工作区' },
        },
        {
          path: 'cron',
          name: 'DesktopCron',
          component: () => import('../desktop/views/DesktopCronView.vue'),
          meta: { title: '定时任务面板' },
          beforeEnter: async () => resolveDefaultWorkspaceToolEntry('cron'),
        },
        {
          path: 'settings',
          name: 'DesktopSettings',
          component: () => import('../desktop/views/DesktopSettingsView.vue'),
          meta: {
            title: '设置',
            allowLoggedOut: true,
          },
        },
      ],
    },
  ],
})

router.beforeEach(async (to) => {
  if (to.meta.allowLoggedOut) {
    return true
  }

  const session = await resolveCloudSession()
  if (session?.loggedIn) {
    return true
  }

  return {
    path: defaultDesktopLoginRoute,
    query: { redirect: to.fullPath },
    replace: true,
  }
})

export default router
