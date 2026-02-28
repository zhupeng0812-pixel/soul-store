<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { NCard, NGrid, NGi, NButton, NTag, NSpin, useMessage } from 'naive-ui'
import { listTemplates, listBuiltinTemplates, deleteTemplate } from '../../api/templates'
import type { TemplateListResponse } from '../../types'
import { formatDate } from '../../utils/format'

const router = useRouter()
const message = useMessage()
const list = ref<TemplateListResponse[]>([])
const loading = ref(true)

onMounted(async () => {
  loading.value = true
  try {
    const [custom, builtin] = await Promise.all([
      listTemplates({ limit: 100 }),
      listBuiltinTemplates().catch(() => [] as TemplateListResponse[]),
    ])
    list.value = [...builtin, ...custom]
  } finally {
    loading.value = false
  }
})

function handleDelete(t: TemplateListResponse) {
  if (t.is_builtin) {
    message.warning('内置模板不可删除')
    return
  }
  if (!confirm(`确定删除模板「${t.name}」？`)) return
  deleteTemplate(t.id)
    .then(() => {
      message.success('已删除')
      list.value = list.value.filter((x) => x.id !== t.id)
    })
    .catch(() => message.error('删除失败'))
}
</script>

<template>
  <div class="space-y-4">
    <h1 class="text-2xl font-semibold text-gray-800">模板列表</h1>
    <NSpin :show="loading">
      <NGrid :cols="1" :x-gap="16" :y-gap="16" responsive="screen" item-responsive>
        <NGi v-for="t in list" :key="t.id" span="1 400:2 600:3 800:4">
          <NCard class="cursor-pointer transition hover:shadow" @click="router.push(`/templates/${t.id}`)">
            <template #header>
              <span class="text-lg">{{ t.icon || '📄' }} {{ t.name }}</span>
              <NTag v-if="t.is_builtin" size="small" type="info" class="ml-2">内置</NTag>
            </template>
            <p class="line-clamp-2 text-gray-600">{{ t.description || '—' }}</p>
            <div class="mt-2 flex items-center justify-between text-sm text-gray-500">
              <span>使用 {{ t.usage_count }} 次</span>
              <span>{{ formatDate(t.updated_at) }}</span>
            </div>
            <template #footer>
              <NButton size="small" @click.stop="router.push(`/souls/create?template=${t.id}`)">用此模板创建灵魂</NButton>
              <NButton v-if="!t.is_builtin" size="small" type="error" @click.stop="handleDelete(t)">删除</NButton>
            </template>
          </NCard>
        </NGi>
      </NGrid>
    </NSpin>
  </div>
</template>
