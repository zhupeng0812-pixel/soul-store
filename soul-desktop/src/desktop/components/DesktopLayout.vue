<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { desktopApi } from '../api/desktop'
import DesktopIcon from './DesktopIcon.vue'
import DesktopSidebar from './DesktopSidebar.vue'

const route = useRoute()
const title = computed(() => String(route.meta.title || 'Soul Desktop'))
const sidebarCollapsed = ref(true)
const sidebarStorageKey = 'soul-desktop.sidebar-collapsed'

// 通过 preload 注入的平台信息判断是否 macOS
const isMac = (window as any).desktop?.env?.platform === 'darwin'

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
  <div class="flex h-screen flex-col overflow-hidden bg-transparent text-stone-900">
    <!--
      全宽标题栏：
      - macOS hiddenInset 模式下，流量灯按钮 (●●●) 位于窗口左上角 x≈12, y≈12
      - 我们在此处留出 72px 的安全区，确保流量灯不与任何可点击元素重叠
      - -webkit-app-region: drag 让标题栏可拖动窗口
    -->
    <div
      class="titlebar flex h-[38px] shrink-0 items-center"
      style="-webkit-app-region: drag"
    >
      <!-- macOS 流量灯安全区（不可拖动，否则点击会触发拖动） -->
      <div
        v-if="isMac"
        class="w-[76px] shrink-0"
        style="-webkit-app-region: no-drag"
      />

      <!-- 当前页面名称 -->
      <div class="flex min-w-0 flex-1 items-center gap-2 pl-2">
        <span class="select-none text-[12px] font-medium tracking-tight text-[var(--desktop-soft)] opacity-70">
          {{ title }}
        </span>
      </div>

      <!-- Windows / Linux 自定义窗口控制按钮 -->
      <div
        v-if="!isMac"
        class="flex shrink-0 items-center gap-0.5 pr-2"
        style="-webkit-app-region: no-drag"
      >
        <button type="button" class="wc-btn" title="最小化" @click="minimizeWindow">
          <DesktopIcon name="minus" :size="12" />
        </button>
        <button type="button" class="wc-btn" title="最大化/还原" @click="toggleMaximizeWindow">
          <DesktopIcon name="maximize" :size="11" />
        </button>
        <button type="button" class="wc-btn wc-btn-close" title="关闭" @click="closeWindow">
          <DesktopIcon name="close" :size="12" />
        </button>
      </div>
    </div>

    <!-- 主体：侧边栏 + 内容区 -->
    <div class="flex min-h-0 flex-1 overflow-hidden">
      <DesktopSidebar :collapsed="sidebarCollapsed" @toggle="toggleSidebar" />
      <main class="min-h-0 flex-1 overflow-auto p-2 pt-1">
        <router-view />
      </main>
    </div>
  </div>
</template>

<style scoped>
.titlebar {
  background: linear-gradient(
    to bottom,
    rgba(230, 225, 217, 0.72) 0%,
    rgba(230, 225, 217, 0) 100%
  );
}

.wc-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 8px;
  color: var(--desktop-soft);
  transition: background 0.15s, color 0.15s;
}

.wc-btn:hover {
  background: rgba(0, 0, 0, 0.07);
  color: var(--desktop-text);
}

.wc-btn-close:hover {
  background: rgba(239, 68, 68, 0.1);
  color: rgb(185, 28, 28);
}
</style>
