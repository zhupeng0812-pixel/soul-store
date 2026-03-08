<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import DesktopSidebar from './DesktopSidebar.vue'

const route = useRoute()
const title = computed(() => String(route.meta.title || 'Soul Desktop'))
</script>

<template>
  <div class="flex min-h-screen bg-[#f6efe5] text-stone-900">
    <DesktopSidebar />
    <div class="flex min-w-0 flex-1 flex-col">
      <header class="border-b border-amber-200 bg-[#fff9f1] px-8 py-4">
        <div class="text-xs uppercase tracking-[0.3em] text-stone-500">Soul Desktop 1.0</div>
        <div class="mt-1 text-2xl font-semibold tracking-tight">{{ title }}</div>
      </header>
      <main class="flex-1 overflow-auto p-6">
        <router-view />
      </main>
    </div>
  </div>
</template>
