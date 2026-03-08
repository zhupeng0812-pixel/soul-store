<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { desktopApi } from '../api/desktop'
import DesktopIcon from './DesktopIcon.vue'
import DesktopSidebar from './DesktopSidebar.vue'

const route = useRoute()
const title = computed(() => String(route.meta.title || 'Soul Desktop'))
const subtitle = computed(() => String(route.meta.subtitle || 'Soul Desktop 1.0 / Sprint A'))
const sidebarCollapsed = ref(true)
const sidebarStorageKey = 'soul-desktop.sidebar-collapsed'

function toggleSidebar() {
  sidebarCollapsed.value = !sidebarCollapsed.value
}

async function minimizeWindow() {
  await desktopApi.app.minimizeWindow()
}

async function toggleMaximizeWindow() {
  await desktopApi.app.toggleMaximizeWindow()
}

async function closeWindow() {
  await desktopApi.app.closeWindow()
}

onMounted(() => {
  const stored = window.localStorage.getItem(sidebarStorageKey)
  if (stored === 'true' || stored === 'false') {
    sidebarCollapsed.value = stored === 'true'
  }
})

watch(sidebarCollapsed, (value) => {
  window.localStorage.setItem(sidebarStorageKey, String(value))
})
</script>

<template>
  <div class="flex min-h-screen bg-[#f6efe5] text-stone-900">
    <DesktopSidebar :collapsed="sidebarCollapsed" @toggle="toggleSidebar" />
    <div class="flex min-w-0 flex-1 flex-col">
      <header
        class="border-b border-amber-200 bg-[#fff9f1] px-4 py-2.5"
        style="-webkit-app-region: drag"
      >
        <div class="flex items-center justify-between gap-3">
          <div class="flex min-w-0 items-center gap-3">
            <button
              type="button"
              class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-stone-200 bg-white/80 text-stone-600 transition hover:border-stone-300 hover:text-stone-900"
              style="-webkit-app-region: no-drag"
              :title="sidebarCollapsed ? '展开导航' : '收起导航'"
              @click="toggleSidebar"
            >
              <DesktopIcon :name="sidebarCollapsed ? 'sidebar-open' : 'sidebar-close'" :size="18" />
            </button>
            <div class="min-w-0">
              <div class="truncate text-[11px] uppercase tracking-[0.24em] text-stone-500">{{ subtitle }}</div>
              <div class="truncate text-lg font-semibold tracking-tight">{{ title }}</div>
            </div>
          </div>
          <div class="flex items-center gap-1.5" style="-webkit-app-region: no-drag">
            <button
              type="button"
              class="flex h-8 w-8 items-center justify-center rounded-lg border border-stone-200 bg-white/80 text-stone-500 transition hover:border-stone-300 hover:text-stone-900"
              title="最小化"
              @click="minimizeWindow"
            >
              <DesktopIcon name="minus" :size="16" />
            </button>
            <button
              type="button"
              class="flex h-8 w-8 items-center justify-center rounded-lg border border-stone-200 bg-white/80 text-stone-500 transition hover:border-stone-300 hover:text-stone-900"
              title="最大化"
              @click="toggleMaximizeWindow"
            >
              <DesktopIcon name="maximize" :size="14" />
            </button>
            <button
              type="button"
              class="flex h-8 w-8 items-center justify-center rounded-lg border border-stone-200 bg-white/80 text-stone-500 transition hover:border-rose-300 hover:bg-rose-50 hover:text-rose-700"
              title="关闭"
              @click="closeWindow"
            >
              <DesktopIcon name="close" :size="15" />
            </button>
          </div>
        </div>
      </header>
      <main class="flex-1 overflow-auto p-4 md:p-5">
        <router-view />
      </main>
    </div>
  </div>
</template>
