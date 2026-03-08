<script setup lang="ts">
import { ref, computed, h, watch } from 'vue'
import { NMenu, NButton, NTooltip } from 'naive-ui'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '../../stores/auth'
import { useResponsive } from '../../composables/useResponsive'
import {
  canAccessSouls,
  canAccessTemplates,
  canAccessShells,
  canAccessEcs,
  canAccessGraph,
  canAccessMonitoring,
  canAccessSettings,
} from '../../utils/permission'

const router = useRouter()
const route = useRoute()
const auth = useAuthStore()
const { isNarrowScreen } = useResponsive()

// 响应式折叠状态
const collapsed = ref(isNarrowScreen.value)

// 监听屏幕宽度变化，自动折叠/展开
watch(isNarrowScreen, (narrow) => {
  collapsed.value = narrow
}, { immediate: true })

const iconMap: Record<string, string> = {
  dashboard: '📊',
  'souls-templates': '🌀',
  souls: '🌀',
  'souls-list': '🌀',
  'souls-create': '➕',
  templates: '📄',
  'templates-list': '📄',
  'templates-create': '➕',
  shells: '🖥️',
  'shells-list': '📋',
  openclaw: '🤖',
  'openclaw-list': '📋',
  'openclaw-create': '➕',
  ecs: '☁️',
  'ecs-list': '📋',
  'ecs-create': '➕',
  chat: '💬',
  skills: '🧩',
  'skills-list': '📋',
  'skills-create': '➕',
  models: '🔬',
  'model-providers': '🔌',
  'openclaw-images': '📦',
  playground: '🧪',
  'token-usage': '🪙',
  graph: '🔗',
  'graph-topology': '🌐',
  'graph-org-tree': '🏢',
  monitoring: '📈',
  settings: '🏛️',
  users: '👥',
  orgs: '🏢',
  roles: '🔐',
  apikeys: '🔑',
  profile: '👤',
}

function renderIcon(key: string) {
  return () => h('span', { class: 'sidebar-icon' }, iconMap[key] || '•')
}

const menuOptions = computed(() => {
  const items: Array<{
    label: string
    key: string
    path?: string
    icon?: () => unknown
    children?: Array<{ label: string; key: string; path: string; icon?: () => unknown }>
  }> = []
  // 1. 总览
  items.push({ label: '总览', key: 'dashboard', path: '/', icon: renderIcon('dashboard') })

  // 2. 聊天
  if (canAccessShells(auth.user)) {
    items.push({ label: '聊天', key: 'chat', path: '/chat', icon: renderIcon('chat') })
  }

  // 3. 数据图
  if (canAccessGraph(auth.user)) {
    items.push({
      label: '数据图',
      key: 'graph',
      icon: renderIcon('graph'),
      children: [
        { label: '关系图', key: 'graph-topology', path: '/graph/topology', icon: renderIcon('graph-topology') },
        { label: '组织架构', key: 'graph-org-tree', path: '/graph/org-tree', icon: renderIcon('graph-org-tree') },
      ],
    })
  }

  // 4. 灵魂与模板
  if (canAccessSouls(auth.user) || canAccessTemplates(auth.user)) {
    const stChildren: Array<{ label: string; key: string; path: string; icon?: () => unknown }> = []
    if (canAccessSouls(auth.user)) {
      stChildren.push(
        { label: '灵魂列表', key: 'souls-list', path: '/souls', icon: renderIcon('souls-list') },
        { label: '创建灵魂', key: 'souls-create', path: '/souls/create', icon: renderIcon('souls-create') },
      )
    }
    if (canAccessTemplates(auth.user)) {
      stChildren.push(
        { label: '模板列表', key: 'templates-list', path: '/templates', icon: renderIcon('templates-list') },
        { label: '创建模板', key: 'templates-create', path: '/templates/create', icon: renderIcon('templates-create') },
      )
    }
    items.push({
      label: '灵魂与模板',
      key: 'souls-templates',
      path: '/souls',
      icon: renderIcon('souls-templates'),
      children: stChildren,
    })
  }

  // 5. 壳
  if (canAccessShells(auth.user)) {
    items.push({
      label: '壳',
      key: 'shells',
      path: '/shells',
      icon: renderIcon('shells'),
      children: [{ label: '壳列表', key: 'shells-list', path: '/shells', icon: renderIcon('shells-list') }],
    })
  }

  // 6. OpenClaw
  if (canAccessShells(auth.user)) {
    const openclawChildren = [
      { label: '实例列表', key: 'openclaw-list', path: '/openclaw', icon: renderIcon('openclaw-list') },
      { label: '创建实例', key: 'openclaw-create', path: '/openclaw/create', icon: renderIcon('openclaw-create') },
    ]
    if (canAccessSettings(auth.user)) {
      openclawChildren.push({ label: '镜像管理', key: 'openclaw-images', path: '/openclaw/images', icon: renderIcon('openclaw-images') })
    }
    items.push({ label: 'OpenClaw', key: 'openclaw', path: '/openclaw', icon: renderIcon('openclaw'), children: openclawChildren })
  }

  // 7. 技能库
  items.push({
    label: '技能库',
    key: 'skills',
    path: '/skills',
    icon: renderIcon('skills'),
    children: [
      { label: '技能列表', key: 'skills-list', path: '/skills', icon: renderIcon('skills-list') },
      { label: '上传技能', key: 'skills-new', path: '/skills/new', icon: renderIcon('skills-create') },
    ],
  })

  // 模型（技能库之后）
  {
    const modelChildren: Array<{ label: string; key: string; path: string; icon?: () => unknown }> = []
    if (canAccessSettings(auth.user)) {
      modelChildren.push({ label: '模型管理', key: 'model-providers', path: '/settings/model-providers', icon: renderIcon('model-providers') })
    }
    modelChildren.push({ label: '模型测试', key: 'playground', path: '/playground', icon: renderIcon('playground') })
    if (canAccessMonitoring(auth.user)) {
      modelChildren.push({ label: 'Token 统计', key: 'token-usage', path: '/monitoring/tokens', icon: renderIcon('token-usage') })
    }
    items.push({ label: '模型', key: 'models', path: '/playground', icon: renderIcon('models'), children: modelChildren })
  }

  // 8. ECS
  if (canAccessEcs(auth.user)) {
    items.push({
      label: 'ECS',
      key: 'ecs',
      path: '/ecs',
      icon: renderIcon('ecs'),
      children: [
        { label: 'ECS 列表', key: 'ecs-list', path: '/ecs', icon: renderIcon('ecs-list') },
        { label: '创建 ECS', key: 'ecs-create', path: '/ecs/create', icon: renderIcon('ecs-create') },
      ],
    })
  }

  // 9. 组织管理
  if (canAccessSettings(auth.user)) {
    items.push({
      label: '组织管理',
      key: 'settings',
      path: '/settings/users',
      icon: renderIcon('settings'),
      children: [
        { label: '用户', key: 'users', path: '/settings/users', icon: renderIcon('users') },
        { label: '组织与部门', key: 'orgs', path: '/settings/orgs', icon: renderIcon('orgs') },
        { label: '角色', key: 'roles', path: '/settings/roles', icon: renderIcon('roles') },
        { label: 'API Key', key: 'apikeys', path: '/settings/apikeys', icon: renderIcon('apikeys') },
      ],
    })
  }

  // 10. 个人设置
  items.push({ label: '个人设置', key: 'profile', path: '/profile', icon: renderIcon('profile') })
  return items
})

const keyToPath: Record<string, string> = {
  dashboard: '/',
  'souls-list': '/souls',
  'souls-create': '/souls/create',
  'templates-list': '/templates',
  'templates-create': '/templates/create',
  'shells-list': '/shells',
  'openclaw-list': '/openclaw',
  'openclaw-create': '/openclaw/create',
  chat: '/chat',
  'skills-list': '/skills',
  'skills-new': '/skills/new',
  'graph-topology': '/graph/topology',
  'graph-org-tree': '/graph/org-tree',
  'token-usage': '/monitoring/tokens',
  'ecs-list': '/ecs',
  'ecs-create': '/ecs/create',
  users: '/settings/users',
  orgs: '/settings/orgs',
  roles: '/settings/roles',
  apikeys: '/settings/apikeys',
  'model-providers': '/settings/model-providers',
  'openclaw-images': '/openclaw/images',
  playground: '/playground',
  profile: '/profile',
}

const activeKey = computed(() => {
  const path = route.path
  if (path === '/') return 'dashboard'
  if (path === '/profile') return 'profile'
  // 灵魂与模板
  if (path.startsWith('/souls/create')) return 'souls-create'
  if (path.startsWith('/souls')) return 'souls-list'
  if (path.startsWith('/templates/create')) return 'templates-create'
  if (path.startsWith('/templates')) return 'templates-list'
  // 壳 & OpenClaw
  if (path.startsWith('/shells')) return 'shells-list'
  if (path.startsWith('/openclaw/images')) return 'openclaw-images'
  if (path.startsWith('/openclaw')) return path === '/openclaw' ? 'openclaw-list' : path === '/openclaw/create' ? 'openclaw-create' : 'openclaw-list'
  if (path.startsWith('/chat')) return 'chat'
  if (path.startsWith('/skills')) return path === '/skills' ? 'skills-list' : path === '/skills/new' ? 'skills-new' : 'skills-list'
  // 模型
  if (path.startsWith('/settings/model-providers')) return 'model-providers'
  if (path.startsWith('/playground')) return 'playground'
  if (path.startsWith('/monitoring/tokens')) return 'token-usage'
  // 数据图
  if (path.startsWith('/graph/topology')) return 'graph-topology'
  if (path.startsWith('/graph/org-tree')) return 'graph-org-tree'
  // ECS
  if (path.startsWith('/ecs')) return path === '/ecs' ? 'ecs-list' : path === '/ecs/create' ? 'ecs-create' : 'ecs-list'
  // 组织管理
  if (path.startsWith('/settings/users')) return 'users'
  if (path.startsWith('/settings/orgs')) return 'orgs'
  if (path.startsWith('/settings/roles')) return 'roles'
  if (path.startsWith('/settings/apikeys')) return 'apikeys'
  return 'dashboard'
})

function handleUpdateValue(key: string) {
  const path = keyToPath[key]
  if (path) router.push(path)
}
</script>

<template>
  <aside
    class="sidebar flex h-full shrink-0 flex-col overflow-hidden border-r border-gray-200 bg-white transition-[width] duration-200"
    :class="collapsed ? 'w-[64px]' : 'w-56'"
  >
    <div
      class="flex h-14 items-center border-b border-gray-100"
      :class="collapsed ? 'justify-center px-0' : 'justify-between px-3'"
    >
      <span v-if="!collapsed" class="font-semibold text-gray-800">SoulStore</span>
      <NTooltip v-if="collapsed" placement="right">
        <template #trigger>
          <NButton
            quaternary
            circle
            size="small"
            @click="collapsed = !collapsed"
          >
            →
          </NButton>
        </template>
        展开菜单
      </NTooltip>
      <NButton
        v-else
        quaternary
        circle
        size="small"
        class="shrink-0"
        @click="collapsed = !collapsed"
      >
        ←
      </NButton>
    </div>
    <div class="flex-1 min-h-0">
      <NMenu
        :value="activeKey"
        :options="(menuOptions as any)"
        :collapsed="collapsed"
        :collapsed-width="64"
        class="h-full overflow-auto"
        style="height: 100%"
        @update:value="handleUpdateValue"
      />
    </div>
  </aside>
</template>

<style scoped>
.sidebar-icon {
  font-size: 1.1rem;
  line-height: 1;
}
</style>
