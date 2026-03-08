<script setup lang="ts">
import { onUnmounted, watch } from 'vue'
import { type BreadcrumbItem, clearPageBreadcrumbs, setPageBreadcrumbs } from './pageHeader'

const props = defineProps<{
  items: BreadcrumbItem[]
}>()

watch(
  () => props.items,
  (items) => {
    setPageBreadcrumbs(items)
  },
  { immediate: true, deep: true },
)

onUnmounted(() => {
  clearPageBreadcrumbs()
})
</script>

<template>
  <span class="hidden" aria-hidden="true" />
</template>
