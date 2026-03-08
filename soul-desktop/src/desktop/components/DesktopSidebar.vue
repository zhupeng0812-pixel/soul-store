<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { NButton } from 'naive-ui'
import { desktopApi } from '../api/desktop'

const route = useRoute()
const router = useRouter()
const version = ref('')

const navItems = [
  { label: '首页', path: '/desktop/home' },
  { label: '工作区', path: '/desktop/workspaces' },
  { label: '技能', path: '/desktop/skills' },
  { label: '设置', path: '/desktop/settings' },
]

const activePath = computed(() => route.path)

onMounted(async () => {
  version.value = await desktopApi.app.getVersion().catch(() => '')
})
</script>

<template>
  <aside class="desktop-sidebar flex h-screen w-64 shrink-0 flex-col border-r border-amber-200 bg-[#1f1a17] px-4 py-5 text-stone-100">
    <div class="mb-6">
      <div class="text-xs uppercase tracking-[0.35em] text-amber-200/70">Soul</div>
      <div class="mt-2 text-2xl font-semibold tracking-tight">Desktop</div>
      <div class="mt-1 text-sm text-stone-400">Sprint A: 工作区与文件基础</div>
    </div>

    <nav class="flex flex-1 flex-col gap-2">
      <button
        v-for="item in navItems"
        :key="item.path"
        type="button"
        class="rounded-xl px-4 py-3 text-left text-sm transition"
        :class="activePath.startsWith(item.path) ? 'bg-amber-200 text-stone-900' : 'bg-transparent text-stone-300 hover:bg-white/10 hover:text-white'"
        @click="router.push(item.path)"
      >
        {{ item.label }}
      </button>
    </nav>

    <div class="mt-6 rounded-2xl border border-white/10 bg-white/5 p-4">
      <div class="text-xs uppercase tracking-[0.25em] text-stone-500">Soul Desktop</div>
      <div class="mt-2 text-sm leading-6 text-stone-300">
        当前只冻结桌面工作区、文件编辑、恢复与设置基础。Runtime、远程协作和技能中心按后续 Sprint 逐步补强。
      </div>
      <NButton class="mt-3" block secondary strong @click="router.push('/desktop/workspaces')">
        打开工作区
      </NButton>
    </div>

    <div class="mt-4 text-xs text-stone-500">v{{ version || '0.0.0' }}</div>
  </aside>
</template>
