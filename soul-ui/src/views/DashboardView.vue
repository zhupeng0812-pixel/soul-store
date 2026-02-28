<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { NGrid, NGi, NCard, NStatistic, NSpin, NButton } from 'naive-ui'
import BreadcrumbNav from '../components/layout/BreadcrumbNav.vue'
import { listSouls } from '../api/souls'
import { listTemplates } from '../api/templates'
import { listShells } from '../api/shells'
import type { SoulListResponse } from '../types'
import { formatRelative } from '../utils/format'

const souls = ref<SoulListResponse[]>([])
const soulCount = ref(0)
const templateCount = ref(0)
const shellCount = ref(0)
const shellOnlineCount = ref(0)
const loading = ref(true)
const breadcrumbItems = [{ label: '总览' }]

onMounted(async () => {
  try {
    const [soulList, templateList, shellList] = await Promise.all([
      listSouls({ limit: 100 }),
      listTemplates({ limit: 1 }).then((list) => list),
      listShells(),
    ])
    souls.value = soulList.slice(0, 5)
    soulCount.value = soulList.length
    templateCount.value = templateList.length
    shellCount.value = shellList.length
    shellOnlineCount.value = shellList.filter(
      (s) => (s.health?.status as string) === 'online'
    ).length
  } catch {
    soulCount.value = 0
    templateCount.value = 0
    shellCount.value = 0
    shellOnlineCount.value = 0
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
            <NStatistic label="壳">
              <template #default>
                {{ shellOnlineCount }} / {{ shellCount }} 在线
              </template>
            </NStatistic>
          </NCard>
        </NGi>
        <NGi>
          <NCard>
            <NStatistic label="同步" value="-" />
          </NCard>
        </NGi>
      </NGrid>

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
