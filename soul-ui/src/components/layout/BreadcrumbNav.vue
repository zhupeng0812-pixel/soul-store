<script setup lang="ts">
import { NBreadcrumb, NBreadcrumbItem } from 'naive-ui'
import { useRouter } from 'vue-router'

export interface BreadcrumbItem {
  label: string
  path?: string
}

const props = defineProps<{
  items: BreadcrumbItem[]
}>()

const router = useRouter()

function go(path: string | undefined) {
  if (path) router.push(path)
}
</script>

<template>
  <NBreadcrumb class="mb-4">
    <NBreadcrumbItem
      v-for="(item, index) in items"
      :key="index"
      :clickable="!!item.path && index < items.length - 1"
      :on-click="item.path && index < items.length - 1 ? () => go(item.path!) : undefined"
    >
      {{ item.label }}
    </NBreadcrumbItem>
  </NBreadcrumb>
</template>
