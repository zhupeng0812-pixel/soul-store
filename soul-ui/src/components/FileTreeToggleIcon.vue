<script setup lang="ts">
defineProps<{
  collapsed: boolean
}>()
</script>

<template>
  <svg
    viewBox="0 0 16 16"
    fill="none"
    stroke="currentColor"
    stroke-width="1.2"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    class="file-tree-toggle-icon"
  >
    <rect x="1.5" y="2.5" width="13" height="11" rx="1.5" />
    <rect x="2.75" y="3.75" width="2.5" height="8.5" rx="0.75" class="file-tree-toggle-sidebar" />
    <path d="M6.5 3.5v9" />
    <path v-if="collapsed" d="M8.5 6 11 8 8.5 10" />
    <path v-else d="M10.5 6 8 8 10.5 10" />
  </svg>
</template>

<style scoped>
.file-tree-toggle-icon {
  display: block;
  width: 14px;
  height: 14px;
}

.file-tree-toggle-sidebar {
  fill: currentColor;
  opacity: 0.18;
  stroke: none;
}
</style>
