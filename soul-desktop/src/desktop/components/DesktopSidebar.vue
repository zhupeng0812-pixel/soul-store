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
    class="desktop-sidebar flex h-screen shrink-0 flex-col px-2 py-0 text-stone-100 transition-[width] duration-200"
    :class="props.collapsed ? 'w-[84px]' : 'w-[236px]'"
  >
    <div class="flex h-full flex-col rounded-[28px] border border-white/8 bg-[#171b22] px-3 py-3 shadow-[0_18px_48px_rgba(15,18,23,0.28)]">
      <div
        class="mb-4 flex"
        :class="props.collapsed ? 'justify-center' : 'items-center justify-between gap-2'"
      >
        <div
          v-if="!props.collapsed"
          class="flex h-12 flex-1 min-w-0 items-center gap-3 rounded-[20px] border border-white/10 bg-white/5 px-3"
        >
          <span class="flex h-9 w-9 items-center justify-center rounded-2xl bg-[#d7e3e2] text-[#171b22] shadow-[inset_0_1px_0_rgba(255,255,255,0.35)]">
            <DesktopIcon name="app" :size="16" />
          </span>
          <span class="min-w-0">
            <span class="block text-[11px] uppercase tracking-[0.28em] text-[#8da2b5]">Soul</span>
            <span class="mt-0.5 block truncate text-sm font-semibold tracking-tight text-white">Desktop</span>
          </span>
        </div>
        <button
          type="button"
          class="flex h-10 w-10 shrink-0 items-center justify-center rounded-[16px] border border-white/10 bg-white/5 text-[#a8b3bf] transition hover:bg-white/10 hover:text-white"
          :title="props.collapsed ? '展开导航' : '收起导航'"
          @click="emit('toggle')"
        >
          <DesktopIcon :name="props.collapsed ? 'sidebar-open' : 'sidebar-close'" :size="17" />
        </button>
      </div>

      <nav
        class="flex flex-1 flex-col gap-1.5"
        :class="props.collapsed ? 'items-center' : ''"
      >
        <button
          v-for="item in navItems"
          :key="item.path"
          type="button"
          class="flex items-center rounded-[18px] text-left text-sm transition"
          :title="props.collapsed ? item.label : undefined"
          :class="
            [
              props.collapsed ? 'h-12 w-12 justify-center px-0' : 'w-full gap-3 px-3 py-2.5',
              activePath.startsWith(item.path)
                ? 'bg-[#eef3f7] text-[#171b22] shadow-[0_10px_22px_rgba(18,22,28,0.18)]'
                : 'bg-transparent text-[#a8b3bf] hover:bg-white/8 hover:text-white',
            ]
          "
          @click="router.push(item.path)"
        >
          <span
            class="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl"
            :class="activePath.startsWith(item.path) ? 'bg-[#d8e4eb]' : 'bg-white/5'"
          >
            <DesktopIcon :name="item.icon" :size="18" />
          </span>
          <span v-if="!props.collapsed" class="truncate font-medium">{{ item.label }}</span>
        </button>
      </nav>

      <div class="mt-3 flex items-center justify-center rounded-2xl border border-white/6 bg-white/5 px-3 py-2 text-center text-[11px] text-[#7f8b97]">
        v{{ version || '0.0.0' }}
      </div>
    </div>
  </aside>
</template>
