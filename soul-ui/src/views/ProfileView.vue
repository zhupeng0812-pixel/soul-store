<script setup lang="ts">
import { useRouter } from 'vue-router'
import { NCard, NDescriptions, NDescriptionsItem, NButton } from 'naive-ui'
import { useAuthStore } from '../stores/auth'
import BreadcrumbNav from '../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const auth = useAuthStore()

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: '个人设置' }]
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <h1 class="text-2xl font-semibold text-gray-800">个人设置</h1>
    <NCard title="账号信息">
      <NDescriptions :column="1">
        <NDescriptionsItem label="用户名">{{ auth.user?.username ?? '—' }}</NDescriptionsItem>
        <NDescriptionsItem label="显示名">{{ auth.user?.display_name ?? '—' }}</NDescriptionsItem>
        <NDescriptionsItem label="邮箱">{{ auth.user?.email ?? '—' }}</NDescriptionsItem>
        <NDescriptionsItem label="类型">{{ auth.user?.type ?? '—' }}</NDescriptionsItem>
      </NDescriptions>
    </NCard>
    <NCard title="快捷入口">
      <div class="flex flex-wrap gap-3">
        <NButton @click="router.push('/settings/apikeys')">管理 API Key</NButton>
      </div>
    </NCard>
  </div>
</template>
