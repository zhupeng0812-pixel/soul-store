<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { NGrid, NGi, NCard, NStatistic, NSpin, NButton, NTag, NSpace } from 'naive-ui'
import BreadcrumbNav from '../components/layout/BreadcrumbNav.vue'
import { listSouls } from '../api/souls'
import { listTemplates } from '../api/templates'
import { listShells } from '../api/shells'
import { listOpenClawInstances } from '../api/openclaw'
import type { SoulListResponse, OpenClawInstanceListResponse } from '../types'
import { formatRelative } from '../utils/format'

const router = useRouter()
const souls = ref<SoulListResponse[]>([])
const soulCount = ref(0)
const templateCount = ref(0)
const shellCount = ref(0)
const onlineInstances = ref<OpenClawInstanceListResponse[]>([])
const allInstances = ref<OpenClawInstanceListResponse[]>([])
const loading = ref(true)
const breadcrumbItems = [{ label: '总览' }]

const hasNoInstances = computed(() => allInstances.value.length === 0)
const hasNoOnline = computed(() => onlineInstances.value.length === 0 && allInstances.value.length > 0)

onMounted(async () => {
  try {
    const [soulList, templateList, shellList, instanceList] = await Promise.all([
      listSouls({ limit: 100 }),
      listTemplates({ limit: 1 }).then((list) => list),
      listShells(),
      listOpenClawInstances(),
    ])
    souls.value = soulList.slice(0, 5)
    soulCount.value = soulList.length
    templateCount.value = templateList.length
    shellCount.value = shellList.length
    allInstances.value = instanceList
    onlineInstances.value = instanceList.filter((i) => i.bridge_connected)
  } catch {
    soulCount.value = 0
    templateCount.value = 0
    shellCount.value = 0
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="space-y-6">
    <BreadcrumbNav :items="breadcrumbItems" />
    <NSpin :show="loading">
      <NGrid :cols="4" :x-gap="16">
        <NGi>
          <NCard>
            <NStatistic label="灵魂" :value="soulCount" />
          </NCard>
        </NGi>
        <NGi>
          <NCard>
            <NStatistic label="模板" :value="templateCount" />
          </NCard>
        </NGi>
        <NGi>
          <NCard>
            <NStatistic label="壳 / 实例" :value="`${onlineInstances.length} / ${allInstances.length}`" />
          </NCard>
        </NGi>
        <NGi>
          <NCard
            class="cursor-pointer transition-shadow hover:shadow-md"
            @click="router.push('/chat')"
          >
            <NStatistic label="开始聊天">
              <template #default>
                <span class="text-lg">💬</span>
              </template>
            </NStatistic>
          </NCard>
        </NGi>
      </NGrid>

      <!-- Quick start guide -->
      <NCard v-if="!loading && hasNoInstances" class="mt-6" title="🚀 快速开始">
        <div class="space-y-3 text-sm text-gray-600">
          <p>按以下步骤创建你的第一个 AI 实例：</p>
          <div class="flex items-start gap-3 rounded-lg bg-gray-50 p-3">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-500 text-xs text-white">1</span>
            <div>
              <span class="font-medium text-gray-800">注册 ECS</span>
              <span class="text-gray-500"> — 添加一台用于部署的服务器</span>
              <div class="mt-1">
                <NButton size="tiny" @click="router.push('/ecs/create')">添加 ECS</NButton>
              </div>
            </div>
          </div>
          <div class="flex items-start gap-3 rounded-lg bg-gray-50 p-3">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-500 text-xs text-white">2</span>
            <div>
              <span class="font-medium text-gray-800">创建灵魂</span>
              <span class="text-gray-500"> — 定义 AI 的人格和能力</span>
              <div class="mt-1">
                <NButton size="tiny" @click="router.push('/souls/create')">创建灵魂</NButton>
              </div>
            </div>
          </div>
          <div class="flex items-start gap-3 rounded-lg bg-gray-50 p-3">
            <span class="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-blue-500 text-xs text-white">3</span>
            <div>
              <span class="font-medium text-gray-800">创建 OpenClaw 实例</span>
              <span class="text-gray-500"> — 选择 ECS、灵魂和 AI 模型</span>
              <div class="mt-1">
                <NButton size="tiny" type="primary" @click="router.push('/openclaw/create')">创建实例</NButton>
              </div>
            </div>
          </div>
        </div>
      </NCard>

      <!-- Online instances quick access -->
      <NCard v-if="!loading && onlineInstances.length > 0" class="mt-6" title="在线实例">
        <ul class="space-y-2">
          <li
            v-for="inst in onlineInstances.slice(0, 5)"
            :key="inst.id"
            class="flex items-center justify-between rounded px-3 py-2 hover:bg-gray-50"
          >
            <div class="flex items-center gap-2">
              <NTag type="success" size="small">在线</NTag>
              <span class="font-medium text-gray-800">{{ inst.name }}</span>
              <span class="text-sm text-gray-400">{{ inst.model_name }}</span>
            </div>
            <NButton size="small" @click="router.push(`/chat/${inst.id}`)">聊天</NButton>
          </li>
        </ul>
        <template #footer>
          <NButton quaternary size="small" @click="router.push('/chat')">查看全部</NButton>
        </template>
      </NCard>

      <!-- No online instances warning -->
      <div
        v-if="!loading && hasNoOnline"
        class="mt-6 rounded-lg border border-yellow-200 bg-yellow-50 p-4 text-sm text-yellow-800"
      >
        当前没有在线实例。前往
        <router-link to="/openclaw" class="font-medium underline">OpenClaw 实例列表</router-link>
        部署一个实例后即可开始聊天。
      </div>

      <NCard v-if="souls.length" class="mt-6" title="最近灵魂">
        <ul class="space-y-2">
          <li
            v-for="s in souls"
            :key="s.id"
            class="flex items-center justify-between rounded px-3 py-2 hover:bg-gray-50"
          >
            <router-link :to="`/souls/${s.id}`" class="font-medium text-gray-800">
              {{ s.name }}
            </router-link>
            <span class="text-sm text-gray-500">v{{ s.version }} · {{ formatRelative(s.updated_at) }}</span>
          </li>
        </ul>
        <template #footer>
          <router-link to="/souls">
            <NButton quaternary size="small">查看全部</NButton>
          </router-link>
          <router-link to="/souls/create" class="ml-2">
            <NButton type="primary" size="small">创建灵魂</NButton>
          </router-link>
        </template>
      </NCard>
    </NSpin>
  </div>
</template>
