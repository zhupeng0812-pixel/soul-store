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
    class="flex h-full shrink-0 flex-col py-1 pl-1.5 pr-1 transition-[width] duration-200"
    :class="props.collapsed ? 'w-[58px]' : 'w-[188px]'"
  >
    <div class="flex h-full flex-col rounded-[20px] border border-white/10 bg-[#171b22] py-2 shadow-[0_16px_40px_rgba(12,15,20,0.26)]">

      <!-- 应用标识区 -->
      <div
        class="mb-1 flex items-center gap-2.5 px-2.5"
        :class="props.collapsed ? 'justify-center' : ''"
      >
        <span
          class="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-[#d7e3e2] shadow-[inset_0_1px_0_rgba(255,255,255,0.3)]"
        >
          <DesktopIcon name="app" :size="15" />
        </span>
        <div v-if="!props.collapsed" class="min-w-0">
          <div class="text-[10px] uppercase tracking-[0.26em] text-[#8da2b5]">Soul</div>
          <div class="text-[13px] font-semibold leading-tight tracking-tight text-white">Desktop</div>
        </div>
      </div>

      <!-- 分割线 -->
      <div class="mx-2.5 mb-1.5 h-px bg-white/8" />

      <!-- 导航列表 -->
      <nav class="flex flex-1 flex-col gap-0.5 px-1.5">
        <button
          v-for="item in navItems"
          :key="item.path"
          type="button"
          class="flex items-center rounded-[14px] text-left transition"
          :title="props.collapsed ? item.label : undefined"
          :class="[
            props.collapsed ? 'h-10 w-10 justify-center mx-auto px-0' : 'w-full gap-2.5 px-2.5 py-2',
            activePath.startsWith(item.path)
              ? 'bg-[#eef3f7] text-[#171b22] shadow-[0_6px_16px_rgba(18,22,28,0.14)]'
              : 'text-[#8a9aaa] hover:bg-white/8 hover:text-white',
          ]"
          @click="router.push(item.path)"
        >
          <span
            class="flex h-7 w-7 shrink-0 items-center justify-center rounded-[10px]"
            :class="activePath.startsWith(item.path) ? 'bg-[#d2e2ea]' : 'bg-white/6'"
          >
            <DesktopIcon :name="item.icon" :size="15" />
          </span>
          <span v-if="!props.collapsed" class="truncate text-[13px] font-medium">{{ item.label }}</span>
        </button>
      </nav>

      <!-- 底部：版本 + 折叠按钮 -->
      <div class="px-1.5 pt-1">
        <div class="mx-1 mb-1.5 h-px bg-white/8" />
        <div
          class="flex items-center px-1"
          :class="props.collapsed ? 'justify-center' : 'justify-between'"
        >
          <span v-if="!props.collapsed" class="pl-1 text-[10px] text-[#485460]">
            v{{ version || '0.0.0' }}
          </span>
          <button
            type="button"
            class="flex h-8 w-8 items-center justify-center rounded-xl text-[#485460] transition hover:bg-white/8 hover:text-[#8a9aaa]"
            :title="props.collapsed ? '展开导航' : '收起导航'"
            @click="emit('toggle')"
          >
            <DesktopIcon :name="props.collapsed ? 'sidebar-open' : 'sidebar-close'" :size="15" />
          </button>
        </div>
      </div>
    </div>
  </aside>
</template>
