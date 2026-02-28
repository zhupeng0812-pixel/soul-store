<script setup lang="ts">
import { ref, onMounted, h, computed } from 'vue'
import { useRouter } from 'vue-router'
import { NDataTable, NButton, NSpace, NInput, NTag, NSpin, useMessage, useDialog } from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { listTemplates, listBuiltinTemplates, deleteTemplate } from '../../api/templates'
import type { TemplateListResponse } from '../../types'
import { formatDate } from '../../utils/format'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const list = ref<TemplateListResponse[]>([])
const loading = ref(true)
const search = ref('')
const categoryFilter = ref('')

const breadcrumbItems = [{ label: '总览', path: '/' }, { label: '模板列表' }]

const filteredList = computed(() => {
  return list.value.filter((t) => {
    const matchSearch = !search.value || t.name.toLowerCase().includes(search.value.toLowerCase()) || (t.description && t.description.toLowerCase().includes(search.value.toLowerCase()))
    const matchCategory = !categoryFilter.value || t.category === categoryFilter.value
    return matchSearch && matchCategory
  })
})

const columns: DataTableColumns<TemplateListResponse> = [
  {
    title: '名称',
    key: 'name',
    ellipsis: { tooltip: true },
    sorter: (a, b) => a.name.localeCompare(b.name),
    render: (r) =>
      h(
        'span',
        { class: 'cursor-pointer text-blue-600 hover:underline', onClick: () => router.push(`/templates/${r.id}`) },
        [r.icon || '📄', ' ', r.name]
      ),
  },
  { title: '描述', key: 'description', ellipsis: { tooltip: true }, width: 200 },
  { title: '分类', key: 'category', width: 100, sorter: (a, b) => (a.category || '').localeCompare(b.category || '') },
  {
    title: '内置',
    key: 'is_builtin',
    width: 80,
    render: (r) => (r.is_builtin ? h(NTag, { size: 'small', type: 'info' }, () => '是') : '—'),
  },
  { title: '使用次数', key: 'usage_count', width: 100, sorter: (a, b) => a.usage_count - b.usage_count },
  {
    title: '更新时间',
    key: 'updated_at',
    width: 180,
    render: (r) => formatDate(r.updated_at),
    sorter: (a, b) => new Date(a.updated_at).getTime() - new Date(b.updated_at).getTime(),
  },
  {
    title: '操作',
    key: 'actions',
    width: 240,
    render: (r) =>
      h(NSpace, null, {
        default: () => [
          h(NButton, { size: 'small', onClick: () => router.push(`/templates/${r.id}`) }, () => '查看'),
          h(NButton, { size: 'small', onClick: () => router.push(`/souls/create?template=${r.id}`) }, () => '用此创建'),
          r.is_builtin ? null : h(NButton, { size: 'small', type: 'error', onClick: () => handleDelete(r) }, () => '删除'),
        ].filter(Boolean),
      }),
  },
]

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
  dialog.warning({
    title: '确认删除',
    content: `确定要删除模板「${t.name}」吗？此操作不可恢复。`,
    positiveText: '确认删除',
    negativeText: '取消',
    onPositiveClick: () => {
      deleteTemplate(t.id)
        .then(() => {
          message.success('已删除')
          list.value = list.value.filter((x) => x.id !== t.id)
        })
        .catch(() => message.error('删除失败'))
    },
  })
}

const categoryOptions = computed(() => {
  const set = new Set(list.value.map((t) => t.category).filter(Boolean))
  return Array.from(set).map((c) => ({ label: c, value: c }))
})
</script>

<template>
  <div class="space-y-4">
    <BreadcrumbNav :items="breadcrumbItems" />
    <div class="flex items-center justify-between">
      <div class="flex flex-wrap gap-4">
        <NInput
          v-model:value="search"
          placeholder="搜索名称或描述"
          clearable
          style="max-width: 240px"
        />
        <NSelect
          v-model:value="categoryFilter"
          :options="categoryOptions"
          placeholder="全部分类"
          clearable
          style="width: 140px"
        />
      </div>
      <NButton type="primary" @click="router.push('/souls/create')">新增灵魂（选模板）</NButton>
    </div>
    <NSpin :show="loading">
      <NDataTable
        :columns="columns"
        :data="filteredList"
        :row-key="(r) => r.id"
      />
    </NSpin>
  </div>
</template>
