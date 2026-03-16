import { createRouter, createWebHashHistory } from 'vue-router'
import { desktopApi } from '../desktop/api/desktop'
import DesktopLayout from '../desktop/components/DesktopLayout.vue'

const defaultDesktopRoute = '/desktop/home'
const defaultDesktopLoginRoute = '/desktop/login'

async function resolveCloudSession() {
  try {
    return await desktopApi.cloud.getSession()
  } catch {
    return null
  }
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
              async beforeEnter(to) {
                const workspaceId = String(to.params.workspaceId || '')
                if (!workspaceId) {
                  return { name: 'DesktopWorkspaces' }
                }
                try {
                  const workspace = await desktopApi.workspaces.get(workspaceId)
                  if (workspace?.workspaceType === 'remote_shell') {
                    return {
                      name: 'DesktopWorkspace',
                      params: { workspaceId },
                    }
                  }
                } catch {
                  return true
                }
                return true
              },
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
          meta: { title: 'Cron 面板' },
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
