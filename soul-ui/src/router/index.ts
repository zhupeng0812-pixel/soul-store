import { createRouter, createWebHistory } from 'vue-router'
import { getRefreshToken } from '../api/client'
import AppLayout from '../components/layout/AppLayout.vue'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/auth/LoginView.vue'),
    meta: { public: true },
  },
  {
    path: '/',
    component: AppLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'Dashboard', component: () => import('../views/DashboardView.vue') },
      { path: 'souls', name: 'SoulList', component: () => import('../views/souls/SoulListView.vue') },
      { path: 'souls/create', name: 'SoulCreate', component: () => import('../views/souls/SoulCreateView.vue') },
      { path: 'souls/:id', name: 'SoulDetail', component: () => import('../views/souls/SoulDetailView.vue') },
      { path: 'templates', name: 'TemplateList', component: () => import('../views/templates/TemplateListView.vue') },
      { path: 'templates/:id', name: 'TemplateDetail', component: () => import('../views/templates/TemplateDetailView.vue') },
      { path: 'shells', name: 'ShellList', component: () => import('../views/shells/ShellListView.vue') },
      { path: 'shells/:id', name: 'ShellDetail', component: () => import('../views/shells/ShellDetailView.vue') },
      { path: 'shells/:id/files', name: 'ShellFiles', component: () => import('../views/shells/ShellFilesView.vue'), props: (r: { params: { id: string } }) => ({ id: r.params.id }) },
      { path: 'settings/users', name: 'UserList', component: () => import('../views/settings/UserListView.vue') },
      { path: 'settings/orgs', name: 'OrgSettings', component: () => import('../views/settings/OrgSettingsView.vue') },
      { path: 'settings/roles', name: 'RoleList', component: () => import('../views/settings/RoleListView.vue') },
      { path: 'settings/apikeys', name: 'ApiKeys', component: () => import('../views/settings/ApiKeyListView.vue') },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach(async (to) => {
  const hasToken = !!getRefreshToken()
  if (to.meta.public && hasToken) {
    return { path: '/', replace: true }
  }
  if (to.meta.requiresAuth && !hasToken) {
    return { path: '/login', query: { redirect: to.fullPath }, replace: true }
  }
  return true
})

export default router
