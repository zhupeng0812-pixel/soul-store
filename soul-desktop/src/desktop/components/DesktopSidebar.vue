<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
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
    class="desktop-sidebar flex h-full shrink-0 flex-col border-r border-[var(--desktop-border)] transition-[width] duration-200"
    :class="props.collapsed ? 'w-[72px]' : 'w-[224px]'"
  >
    <div
      class="flex h-[var(--desktop-titlebar-height)] items-center border-b border-[var(--desktop-border)]"
      :class="props.collapsed ? 'justify-center px-0' : 'px-4'"
    >
      <div
        v-if="props.collapsed"
        class="flex h-9 w-9 items-center justify-center rounded-xl bg-[var(--desktop-brand-soft)] text-[var(--desktop-brand-strong)]"
      >
        <DesktopIcon name="app" :size="16" />
      </div>
      <div v-else class="flex min-w-0 items-center gap-3">
        <span class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[var(--desktop-brand-soft)] text-[var(--desktop-brand-strong)]">
          <DesktopIcon name="app" :size="16" />
        </span>
        <div class="min-w-0">
          <div class="text-[10px] font-semibold uppercase tracking-[0.2em] text-[var(--desktop-soft)]">
            SoulStore
          </div>
          <div class="truncate text-sm font-semibold tracking-[-0.02em] text-slate-900">
            Desktop
          </div>
        </div>
      </div>
    </div>

    <nav class="flex flex-1 flex-col gap-1 overflow-auto px-3 py-4">
      <button
        v-for="item in navItems"
        :key="item.path"
        type="button"
        class="group flex items-center rounded-2xl text-left transition"
        :title="props.collapsed ? item.label : undefined"
        :class="[
          props.collapsed ? 'mx-auto h-11 w-11 justify-center px-0' : 'w-full gap-3 px-3 py-2.5',
          activePath.startsWith(item.path)
            ? 'bg-[var(--desktop-sidebar-active-bg)] text-[var(--desktop-sidebar-active-text)]'
            : 'text-[var(--desktop-sidebar-text)] hover:bg-black/5 hover:text-slate-900',
        ]"
        @click="router.push(item.path)"
      >
        <span
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border transition"
          :class="activePath.startsWith(item.path)
            ? 'border-transparent bg-[var(--desktop-sidebar-icon-active)] text-[var(--desktop-sidebar-active-text)]'
            : 'border-transparent bg-white text-[var(--desktop-sidebar-text)] group-hover:border-[var(--desktop-border)] group-hover:text-slate-900'"
        >
          <DesktopIcon :name="item.icon" :size="15" />
        </span>
        <span v-if="!props.collapsed" class="truncate text-[13px] font-medium">{{ item.label }}</span>
      </button>
    </nav>

    <div class="border-t border-[var(--desktop-border)] px-3 py-3">
      <div
        class="flex items-center"
        :class="props.collapsed ? 'justify-center' : 'justify-between gap-3'"
      >
        <div v-if="!props.collapsed" class="min-w-0">
          <div class="truncate text-[11px] font-medium text-slate-700">
            Soul Desktop
          </div>
          <div class="truncate text-[10px] text-[var(--desktop-soft)]">
            v{{ version || '0.0.0' }}
          </div>
        </div>
        <button
          type="button"
          class="sidebar-toggle flex h-9 w-9 items-center justify-center rounded-xl"
          :title="props.collapsed ? '展开导航' : '收起导航'"
          @click="emit('toggle')"
        >
          <DesktopIcon :name="props.collapsed ? 'sidebar-open' : 'sidebar-close'" :size="16" />
        </button>
      </div>
    </div>
  </aside>
</template>

<style scoped>
.desktop-sidebar {
  background: var(--desktop-sidebar-bg);
  backdrop-filter: blur(18px);
}

.sidebar-toggle {
  color: var(--desktop-sidebar-text);
  transition:
    background 0.18s ease,
    color 0.18s ease;
}

.sidebar-toggle:hover {
  background: rgba(15, 23, 42, 0.05);
  color: var(--desktop-text);
}
</style>
