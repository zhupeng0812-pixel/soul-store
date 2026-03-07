<script setup lang="ts">
import { onMounted } from 'vue'
import { useRouter } from 'vue-router'

const router = useRouter()

onMounted(() => {
  router.replace({ name: 'ModelProviders' })
})
</script>

<template>
  <div class="p-4 text-sm text-gray-500">正在跳转到模型管理...</div>
</template>
