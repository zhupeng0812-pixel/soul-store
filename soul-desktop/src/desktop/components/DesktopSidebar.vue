<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import DesktopIcon from './DesktopIcon.vue'

const props = defineProps<{
  collapsed: boolean
}>()

const emit = defineEmits<{
  (e: 'toggle'): void
}>()

const route = useRoute()
const router = useRouter()
const version = ref('')

const navItems = [
  { label: '首页', path: '/desktop/home', icon: 'home' as const },
  { label: '工作区', path: '/desktop/workspaces', icon: 'workspaces' as const },
  { label: '技能', path: '/desktop/skills', icon: 'skills' as const },
  { label: '设置', path: '/desktop/settings', icon: 'settings' as const },
]

const activePath = computed(() => route.path)

onMounted(async () => {
  version.value = await desktopApi.app.getVersion().catch(() => '')
})
</script>

<template>
  <aside
    class="desktop-sidebar flex h-screen shrink-0 flex-col border-r border-amber-200/60 bg-[#1f1a17] px-3 py-3 text-stone-100 transition-[width] duration-200"
    :class="props.collapsed ? 'w-[76px]' : 'w-[220px]'"
  >
    <div class="mb-4 flex items-center justify-between gap-2">
      <button
        type="button"
        class="flex h-11 min-w-0 items-center gap-3 rounded-2xl border border-white/10 bg-white/5 px-3 text-left transition hover:bg-white/10"
        :class="props.collapsed ? 'w-full justify-center px-0' : 'flex-1'"
        :title="props.collapsed ? 'Soul Desktop' : undefined"
        @click="router.push('/desktop/home')"
      >
        <span class="flex h-8 w-8 items-center justify-center rounded-xl bg-amber-200 text-stone-900">
          <DesktopIcon name="app" :size="16" />
        </span>
        <span v-if="!props.collapsed" class="min-w-0">
          <span class="block text-xs uppercase tracking-[0.28em] text-amber-200/70">Soul</span>
          <span class="mt-0.5 block truncate text-sm font-semibold tracking-tight">Desktop</span>
        </span>
      </button>
      <button
        type="button"
        class="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl border border-white/10 bg-white/5 text-stone-300 transition hover:bg-white/10 hover:text-white"
        :title="props.collapsed ? '展开导航' : '收起导航'"
        @click="emit('toggle')"
      >
        <DesktopIcon :name="props.collapsed ? 'sidebar-open' : 'sidebar-close'" :size="18" />
      </button>
    </div>

    <nav class="flex flex-1 flex-col gap-2">
      <button
        v-for="item in navItems"
        :key="item.path"
        type="button"
        class="flex items-center gap-3 rounded-2xl px-3 py-3 text-left text-sm transition"
        :title="props.collapsed ? item.label : undefined"
        :class="activePath.startsWith(item.path) ? 'bg-amber-200 text-stone-900' : 'bg-transparent text-stone-300 hover:bg-white/10 hover:text-white'"
        @click="router.push(item.path)"
      >
        <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-current/10 bg-black/5">
          <DesktopIcon :name="item.icon" :size="18" />
        </span>
        <span v-if="!props.collapsed" class="truncate">{{ item.label }}</span>
      </button>
    </nav>

    <div v-if="!props.collapsed" class="mt-6 rounded-2xl border border-white/10 bg-white/5 p-4">
      <div class="text-xs uppercase tracking-[0.25em] text-stone-500">Soul Desktop</div>
      <div class="mt-2 text-sm leading-6 text-stone-300">
        当前只冻结桌面工作区、文件编辑、恢复与设置基础。Runtime、远程协作和技能中心按后续 Sprint 逐步补强。
      </div>
      <NButton class="mt-3" block secondary strong @click="router.push('/desktop/workspaces')">
        打开工作区
      </NButton>
    </div>

    <div class="mt-4 text-center text-[11px] text-stone-500">
      <span v-if="props.collapsed">v{{ version || '0.0.0' }}</span>
      <span v-else>v{{ version || '0.0.0' }}</span>
    </div>
  </aside>
</template>
