<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NButton, NEmpty, NSpin, NTag, NSpace, NInput, useMessage } from 'naive-ui'
import { listOpenClawInstances } from '../../api/openclaw'
import { getMyResourceOverview } from '../../api/users'
import { useAuthStore } from '../../stores/auth'
import type { OpenClawInstanceListResponse } from '../../types'
import { canManageOpenClaw, isAdmin, isNormalUser } from '../../utils/permission'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import {
  canChatWithOpenClawInstance,
  getOpenClawChatStatusLabel,
  getOpenClawPrimaryBlocker,
  getOpenClawSourceLabel,
} from '../openclaw/openclawLocalManual'

const router = useRouter()
const message = useMessage()
const auth = useAuthStore()
const instances = ref<OpenClawInstanceListResponse[]>([])
const loading = ref(true)
const search = ref('')
const canManageInstance = computed(() => canManageOpenClaw(auth.user))
const adminUser = computed(() => isAdmin(auth.user))
const hasSoul = ref(false)

const breadcrumbItems = computed(() =>
  adminUser.value
    ? [{ label: '总览', path: '/' }, { label: '聊天' }]
    : [{ label: '聊天' }],
)

const onlineInstances = computed(() =>
  instances.value.filter((i) => canChatWithOpenClawInstance(i)),
)

const offlineInstances = computed(() =>
  instances.value.filter((i) => !canChatWithOpenClawInstance(i)),
)

const filteredOnline = computed(() =>
  onlineInstances.value.filter(
    (i) => !search.value || i.name.toLowerCase().includes(search.value.toLowerCase()),
  ),
)

const filteredOffline = computed(() =>
  offlineInstances.value.filter(
    (i) => !search.value || i.name.toLowerCase().includes(search.value.toLowerCase()),
  ),
)

onMounted(async () => {
  try {
    const [instancesResult, overviewResult] = await Promise.allSettled([
      listOpenClawInstances({ limit: 100 }),
      isNormalUser(auth.user) ? getMyResourceOverview() : Promise.resolve(null),
    ])

    if (instancesResult.status === 'fulfilled') {
      instances.value = instancesResult.value.items
    } else {
      message.error('加载实例列表失败')
    }

    if (overviewResult.status === 'fulfilled' && overviewResult.value) {
      const soulGroup = overviewResult.value.groups.find((group) => group.group_type === 'souls')
      hasSoul.value = (soulGroup?.count ?? 0) > 0
    }
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div v-if="!loading && instances.length > 0" class="flex items-center">
      <NInput
        v-model:value="search"
        placeholder="搜索实例名称"
        clearable
        style="max-width: 240px"
      />
    </div>

    <NSpin :show="loading">
      <NEmpty
        v-if="!loading && instances.length === 0"
        description="还没有 OpenClaw 实例"
      >
        <template #extra>
          <NButton v-if="canManageInstance" type="primary" @click="router.push('/openclaw/create')">
            创建实例
          </NButton>
          <div v-else class="space-y-3 text-center">
            <div class="text-sm text-gray-500">
              {{ hasSoul ? '你已经创建了 Soul，请等待管理员为你创建实例。' : '当前还没有可用实例。请先去个人中心创建灵魂，再等待管理员为你创建实例。' }}
            </div>
            <NButton type="primary" @click="router.push('/me')">
              进入个人中心
            </NButton>
          </div>
        </template>
      </NEmpty>

      <template v-if="filteredOnline.length > 0">
        <h3 class="mb-3 text-base font-semibold text-gray-800">
          在线实例
          <span class="ml-2 text-sm font-normal text-green-500">{{ filteredOnline.length }}</span>
        </h3>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <NCard
            v-for="inst in filteredOnline"
            :key="inst.id"
            hoverable
            class="cursor-pointer transition-shadow hover:shadow-md"
            @click="router.push(`/chat/${inst.id}`)"
          >
            <div class="flex items-center justify-between">
              <span class="font-medium text-gray-800">{{ inst.name }}</span>
              <NTag type="success" size="small">{{ getOpenClawChatStatusLabel(inst) }}</NTag>
            </div>
            <div class="mt-2 text-sm text-gray-500">
              {{ getOpenClawSourceLabel(undefined, inst.ecs_id) }} · {{ inst.model_name || '未配置模型' }}
            </div>
          </NCard>
        </div>
      </template>

      <template v-if="filteredOffline.length > 0">
        <h3 class="mb-3 mt-6 text-base font-semibold text-gray-800">
          待就绪实例
          <span class="ml-2 text-sm font-normal text-gray-400">{{ filteredOffline.length }}</span>
        </h3>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <NCard
            v-for="inst in filteredOffline"
            :key="inst.id"
            class="opacity-60"
          >
            <div class="flex items-center justify-between">
              <span class="font-medium text-gray-800">{{ inst.name }}</span>
              <NSpace :size="4">
                <NTag type="warning" size="small">{{ getOpenClawChatStatusLabel(inst) }}</NTag>
                <NTag type="default" size="small">{{ getOpenClawSourceLabel(undefined, inst.ecs_id) }}</NTag>
              </NSpace>
            </div>
            <div class="mt-2 flex items-center justify-between">
              <span class="text-sm text-gray-500">{{ getOpenClawPrimaryBlocker(inst.chat_ready_blockers) || inst.model_name || '未配置模型' }}</span>
              <NButton
                v-if="canManageInstance"
                size="tiny"
                @click.stop="router.push(`/openclaw/${inst.id}`)"
              >
                查看详情
              </NButton>
            </div>
          </NCard>
        </div>
      </template>

      <NEmpty
        v-if="!loading && instances.length > 0 && filteredOnline.length === 0 && filteredOffline.length === 0"
        description="没有匹配的实例"
      />

      <div
        v-if="!loading && onlineInstances.length === 0 && instances.length > 0"
        class="mt-4 rounded-lg border border-yellow-200 bg-yellow-50 p-4 text-sm text-yellow-800"
      >
        <template v-if="canManageInstance">
          当前没有可聊天实例。请先前往
          <router-link to="/openclaw" class="font-medium text-yellow-900 underline">
            OpenClaw 实例列表
          </router-link>
          检查 ready 状态，或创建一个本地手动实例。
        </template>
        <template v-else>
          当前没有可聊天实例。请联系管理员检查实例状态或分配可用实例。
        </template>
      </div>
    </NSpin>
  </div>
</template>
