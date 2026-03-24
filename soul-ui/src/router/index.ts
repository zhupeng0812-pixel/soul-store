import { createRouter, createWebHistory } from 'vue-router'
import { ensureAccessToken, getRefreshToken } from '../api/client'
import AppLayout from '../components/layout/AppLayout.vue'
import { getDefaultHomePath, isAdmin } from '../utils/permission'

const DINGTALK_BRIDGE_STATE_PREFIXES = ['soulstore-desktop:', 'soulstore-mobile:'] as const

export function isDingtalkBridgeCallbackQuery(query: Record<string, unknown>): boolean {
  const authCode = typeof query.authCode === 'string' ? query.authCode : null
  const code = typeof query.code === 'string' ? query.code : null
  const state = typeof query.state === 'string' ? query.state : null
  if (!(authCode || code) || !state) return false
  return DINGTALK_BRIDGE_STATE_PREFIXES.some((prefix) => state.startsWith(prefix))
}

export function isDingtalkBridgeCallbackRoute(
  path: string,
  query: Record<string, unknown>,
): boolean {
  return (path === '/login' || path === '/login/callback') && isDingtalkBridgeCallbackQuery(query)
}

export function normalizeDingtalkBridgeCallbackPath(
  path: string,
  query: Record<string, unknown>,
): string {
  if (path === '/login' && isDingtalkBridgeCallbackQuery(query)) {
    return '/login/callback'
  }
  return path
}

const routes = [
  {
    path: '/introduce',
    name: 'Introduce',
    component: () => import('../views/public/IntroduceView.vue'),
    meta: { public: true, title: 'SoulStore 介绍' },
  },
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/auth/LoginView.vue'),
    meta: { public: true, redirectIfAuth: true },
  },
  {
    path: '/login/callback',
    name: 'LoginCallback',
    component: () => import('../views/auth/LoginView.vue'),
    meta: { public: true },
  },
  {
    path: '/',
    component: AppLayout,
    meta: { requiresAuth: true },
    children: [
      { path: '', name: 'Dashboard', component: () => import('../views/DashboardView.vue'), meta: { title: '总览' } },
      { path: 'me', name: 'PersonalCenter', component: () => import('../views/me/PersonalCenterView.vue'), meta: { title: '个人中心' } },
      { path: 'me/llm-access', name: 'LlmAccess', component: () => import('../views/me/LlmAccessView.vue'), meta: { title: 'LLM 接入中心' } },
      { path: 'souls', name: 'SoulList', component: () => import('../views/souls/SoulListView.vue'), meta: { title: '灵魂列表' } },
      { path: 'souls/create', name: 'SoulCreate', component: () => import('../views/souls/SoulCreateView.vue'), meta: { title: '创建灵魂' } },
      { path: 'souls/:id', name: 'SoulDetail', component: () => import('../views/souls/SoulDetailView.vue'), meta: { title: '灵魂详情' } },
      { path: 'templates', name: 'TemplateList', component: () => import('../views/templates/TemplateListView.vue'), meta: { title: '模板列表' } },
      { path: 'templates/create', name: 'TemplateCreate', component: () => import('../views/templates/TemplateCreateView.vue'), meta: { title: '创建模板' } },
      { path: 'templates/:id', name: 'TemplateDetail', component: () => import('../views/templates/TemplateDetailView.vue'), meta: { title: '模板详情' } },
      { path: 'shells', name: 'ShellList', component: () => import('../views/shells/ShellListView.vue'), meta: { title: '壳列表' } },
      { path: 'shells/:id', name: 'ShellDetail', component: () => import('../views/shells/ShellDetailView.vue'), meta: { title: '壳详情' } },
      { path: 'shells/:id/files', name: 'ShellFiles', component: () => import('../views/shells/ShellFilesView.vue'), props: (r: { params: { id: string } }) => ({ id: r.params.id }), meta: { title: '壳文件管理' } },
      { path: 'ecs', name: 'EcsList', component: () => import('../views/ecs/EcsListView.vue'), meta: { title: 'ECS 资源池', adminOnly: true } },
      { path: 'ecs/create', name: 'EcsCreate', component: () => import('../views/ecs/EcsCreateView.vue'), meta: { title: '创建 ECS', adminOnly: true } },
      { path: 'ecs/:id', name: 'EcsDetail', component: () => import('../views/ecs/EcsDetailView.vue'), meta: { title: 'ECS 详情', adminOnly: true } },
      { path: 'ecs/:id/edit', name: 'EcsEdit', component: () => import('../views/ecs/EcsEditView.vue'), meta: { title: '编辑 ECS', adminOnly: true } },
      { path: 'openclaw', name: 'OpenClawList', component: () => import('../views/openclaw/OpenClawListView.vue'), meta: { title: 'OpenClaw 实例' } },
      { path: 'openclaw/create', name: 'OpenClawCreate', component: () => import('../views/openclaw/OpenClawCreateView.vue'), meta: { title: '创建 OpenClaw 实例', adminOnly: true } },
      { path: 'openclaw/images', name: 'OpenClawImages', component: () => import('../views/settings/OpenClawImageListView.vue'), meta: { title: 'OpenClaw 镜像管理', adminOnly: true } },
      { path: 'openclaw/:id', name: 'OpenClawDetail', component: () => import('../views/openclaw/OpenClawDetailView.vue'), meta: { title: 'OpenClaw 详情' } },
      { path: 'chat', name: 'ChatSelect', component: () => import('../views/chat/ChatSelectView.vue'), meta: { title: '聊天' } },
      { path: 'chat/:instanceId', name: 'Chat', component: () => import('../views/chat/ChatView.vue'), meta: { title: '聊天' } },
      { path: 'settings/users', name: 'UserList', component: () => import('../views/settings/UserListView.vue'), meta: { title: '用户管理', adminOnly: true } },
      { path: 'settings/orgs', name: 'OrgSettings', component: () => import('../views/settings/OrgSettingsView.vue'), meta: { title: '组织与部门', adminOnly: true } },
      { path: 'settings/roles', name: 'RoleList', component: () => import('../views/settings/RoleListView.vue'), meta: { title: '角色权限', adminOnly: true } },
      { path: 'settings/apikeys', name: 'ApiKeys', component: () => import('../views/settings/ApiKeyListView.vue'), meta: { title: 'API Key' } },
      { path: 'settings/llm-gateway', name: 'LlmGatewaySettings', component: () => import('../views/settings/LlmGatewaySettingsView.vue'), meta: { title: 'LLM Gateway', adminOnly: true } },
      { path: 'settings/client-releases', name: 'ClientReleases', component: () => import('../views/settings/ClientReleaseListView.vue'), meta: { title: '客户端发布', adminOnly: true } },
      { path: 'settings/openclaw-images', redirect: { name: 'OpenClawImages' } },
      { path: 'profile', name: 'Profile', component: () => import('../views/ProfileView.vue'), meta: { title: '个人设置' } },
      { path: 'skills', name: 'SkillList', component: () => import('../views/skills/SkillList.vue'), meta: { title: '技能库' } },
      { path: 'skills/new', name: 'SkillNew', component: () => import('../views/skills/SkillEdit.vue'), meta: { title: '上传技能' } },
      { path: 'skills/:id', name: 'SkillDetail', component: () => import('../views/skills/SkillDetail.vue'), meta: { title: '技能详情' } },
      { path: 'skills/:id/edit', name: 'SkillEdit', component: () => import('../views/skills/SkillEdit.vue'), meta: { title: '编辑技能' } },
      { path: 'skills/review', name: 'SkillReview', component: () => import('../views/skills/SkillReview.vue'), meta: { title: '审核队列', adminOnly: true } },
      { path: 'settings/model-providers', name: 'ModelProviders', component: () => import('../views/settings/ModelProviderListView.vue'), meta: { title: '模型管理', adminOnly: true } },
      { path: 'settings/models', redirect: { name: 'ModelProviders' } },
      { path: 'playground', name: 'Playground', component: () => import('../views/playground/PlaygroundView.vue'), meta: { title: '模型测试' } },
      { path: 'monitoring/tokens', name: 'TokenUsage', component: () => import('../views/monitoring/TokenUsageView.vue'), meta: { title: 'Token 统计', adminOnly: true } },
      { path: 'monitoring/runtime-health', name: 'RuntimeHealth', component: () => import('../views/monitoring/RuntimeHealthView.vue'), meta: { title: '数据库运行态', adminOnly: true } },
      { path: 'graph/topology', name: 'GraphTopology', component: () => import('../views/graph/GraphTopologyView.vue'), meta: { title: '关系图', adminOnly: true } },
      { path: 'graph/org-tree', name: 'OrgTree', component: () => import('../views/graph/OrgTreeView.vue'), meta: { title: '组织架构图', adminOnly: true } },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

async function resolveCurrentUser() {
  const { useAuthStore } = await import('../stores/auth')
  const auth = useAuthStore()
  if (auth.user) return auth.user
  const ok = await ensureAccessToken()
  if (!ok) {
    auth.logout()
    return null
  }
  try {
    return await auth.loadUser()
  } catch {
    auth.logout()
    return null
  }
}

router.beforeEach(async (to) => {
  const hasToken = !!getRefreshToken()
  if (to.meta.public) {
    if (!to.meta.redirectIfAuth) return true
    if (isDingtalkBridgeCallbackRoute(to.path, to.query)) return true
    if (!hasToken) return true
    const user = await resolveCurrentUser()
    if (!user) return true
    return { path: getDefaultHomePath(user), replace: true }
  }
  if (to.meta.requiresAuth && !hasToken) {
    return { path: '/login', query: { redirect: to.fullPath }, replace: true }
  }

  if (!hasToken) return true

  const user = await resolveCurrentUser()
  if (!user) {
    return { path: '/login', query: { redirect: to.fullPath }, replace: true }
  }

  const homePath = getDefaultHomePath(user)
  if (to.path === '/' && !isAdmin(user)) {
    return { path: homePath, replace: true }
  }

  if (!isAdmin(user) && to.path === '/profile') {
    return { path: '/me', replace: true }
  }

  if (!isAdmin(user) && to.path.startsWith('/skills')) {
    return { path: homePath, replace: true }
  }

  if (to.meta.adminOnly && !isAdmin(user)) {
    return { path: homePath, replace: true }
  }
  return true
})

export default router
