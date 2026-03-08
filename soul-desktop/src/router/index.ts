import { createRouter, createWebHashHistory } from 'vue-router'
import DesktopLayout from '../desktop/components/DesktopLayout.vue'

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: '/',
      redirect: '/desktop/home',
    },
    {
      path: '/desktop',
      component: DesktopLayout,
      children: [
        {
          path: '',
          redirect: '/desktop/home',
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
          name: 'DesktopWorkspace',
          component: () => import('../desktop/views/DesktopWorkspaceView.vue'),
          meta: { title: '工作区详情' },
        },
        {
          path: 'skills',
          name: 'DesktopSkills',
          component: () => import('../desktop/views/DesktopSkillsView.vue'),
          meta: { title: '技能中心' },
        },
        {
          path: 'settings',
          name: 'DesktopSettings',
          component: () => import('../desktop/views/DesktopSettingsView.vue'),
          meta: { title: '设置' },
        },
      ],
    },
  ],
})

export default router
