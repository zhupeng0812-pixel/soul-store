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
  <div class="flex h-screen overflow-hidden bg-transparent text-stone-900">
    <DesktopSidebar :collapsed="sidebarCollapsed" @toggle="toggleSidebar" />
    <div class="flex min-h-0 min-w-0 flex-1 flex-col px-2 pb-2 pt-2">
      <header
        class="desktop-panel shrink-0 flex items-center justify-between gap-3 px-4 py-2.5"
        style="-webkit-app-region: drag"
      >
        <div class="flex min-w-0 items-center gap-3">
          <div class="min-w-0">
            <div class="desktop-kicker truncate">{{ subtitle }}</div>
            <div class="truncate text-[17px] font-semibold tracking-[-0.03em]">{{ title }}</div>
          </div>
        </div>
        <div class="flex items-center gap-1.5" style="-webkit-app-region: no-drag">
          <button
            type="button"
            class="flex h-8 w-8 items-center justify-center rounded-xl border border-[var(--desktop-border)] bg-white/82 text-stone-500 transition hover:border-[var(--desktop-border-strong)] hover:text-stone-900"
            title="最小化"
            @click="minimizeWindow"
          >
            <DesktopIcon name="minus" :size="16" />
          </button>
          <button
            type="button"
            class="flex h-8 w-8 items-center justify-center rounded-xl border border-[var(--desktop-border)] bg-white/82 text-stone-500 transition hover:border-[var(--desktop-border-strong)] hover:text-stone-900"
            title="最大化"
            @click="toggleMaximizeWindow"
          >
            <DesktopIcon name="maximize" :size="14" />
          </button>
          <button
            type="button"
            class="flex h-8 w-8 items-center justify-center rounded-xl border border-[var(--desktop-border)] bg-white/82 text-stone-500 transition hover:border-rose-300 hover:bg-rose-50 hover:text-rose-700"
            title="关闭"
            @click="closeWindow"
          >
            <DesktopIcon name="close" :size="15" />
          </button>
        </div>
      </header>
      <main class="min-h-0 flex-1 overflow-auto px-1 pb-1 pt-3">
        <router-view />
      </main>
    </div>
  </div>
</template>
