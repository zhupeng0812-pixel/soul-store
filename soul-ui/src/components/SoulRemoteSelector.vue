<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  NButton,
  NEmpty,
  NInput,
  NModal,
  NSelect,
  NSpin,
  NSpace,
  NTag,
  useMessage,
} from 'naive-ui'
import { listDepartments } from '../api/orgs'
import { listSouls } from '../api/souls'
import { useAuthStore } from '../stores/auth'
import type { DepartmentResponse, SoulListResponse } from '../types'
import { formatDate } from '../utils/format'

const props = defineProps<{
  modelValue: string | null
  initialName?: string | null
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string | null]
  select: [value: SoulListResponse | null]
}>()

const auth = useAuthStore()
const message = useMessage()

const showModal = ref(false)
const loading = ref(false)
const search = ref('')
const selectedDepartmentId = ref<string | null>(null)
const items = ref<SoulListResponse[]>([])
const departments = ref<DepartmentResponse[]>([])
const selectedSoul = ref<SoulListResponse | null>(null)
const page = ref(1)
const pageSize = 20
const lastFetchSize = ref(0)
const totalCount = ref(0)
const initialLabel = ref(props.initialName || '')

const isAdmin = computed(() => {
  const t = auth.user?.type
  return t === 'admin' || t === 'superadmin'
})

const departmentOptions = computed(() => [
  { label: '全部部门', value: '' },
  ...departments.value.map((dept) => ({ label: dept.name, value: dept.id })),
])

const selectedSummary = computed(() => {
  if (selectedSoul.value) {
    const deptText = (selectedSoul.value.owner_department_names || []).join(' / ')
    return {
      title: selectedSoul.value.name,
      subtitle: [
        selectedSoul.value.owner_display_name || selectedSoul.value.owner_username || '',
        deptText,
      ].filter(Boolean).join(' · '),
    }
  }
  if (initialLabel.value) {
    return { title: initialLabel.value, subtitle: '已预填，可重新选择' }
  }
  return null
})

watch(() => props.initialName, (value) => {
  initialLabel.value = value || ''
})

watch(() => props.modelValue, (value) => {
  if (!value) {
    selectedSoul.value = null
    initialLabel.value = ''
    emit('select', null)
  }
})

async function maybeLoadDepartments() {
  try {
    if (!auth.user) await auth.loadUser()
    const orgId = auth.user?.org_id
    if (!isAdmin.value || !orgId) return
    departments.value = await listDepartments(orgId)
  } catch {
    // ignore
  }
}

async function loadSouls(reset = true) {
  loading.value = true
  try {
    if (reset) page.value = 1
    const data = await listSouls({
      limit: pageSize,
      offset: (page.value - 1) * pageSize,
      search: search.value.trim() || undefined,
      department_id: selectedDepartmentId.value || undefined,
    })
    items.value = data.items
    totalCount.value = data.total
    lastFetchSize.value = data.items.length
  } catch {
    message.error('灵魂列表加载失败')
  } finally {
    loading.value = false
  }
}

function openModal() {
  showModal.value = true
  void loadSouls(true)
}

function pickSoul(item: SoulListResponse) {
  selectedSoul.value = item
  initialLabel.value = item.name
  emit('update:modelValue', item.id)
  emit('select', item)
  showModal.value = false
}

function clearSelection() {
  selectedSoul.value = null
  initialLabel.value = ''
  emit('update:modelValue', null)
  emit('select', null)
}

async function nextPage() {
  if (page.value * pageSize >= totalCount.value) return
  page.value += 1
  await loadSouls(false)
}

async function prevPage() {
  if (page.value <= 1) return
  page.value -= 1
  await loadSouls(false)
}

onMounted(() => {
  void maybeLoadDepartments()
})
</script>

<template>
  <div class="w-full space-y-3">
    <div
      v-if="selectedSummary"
      class="rounded-lg border border-slate-200 bg-slate-50 px-3 py-3"
    >
      <div class="text-sm font-medium text-slate-800">{{ selectedSummary.title }}</div>
      <div v-if="selectedSummary.subtitle" class="mt-1 text-xs text-slate-500">{{ selectedSummary.subtitle }}</div>
    </div>
    <div v-else class="rounded-lg border border-dashed border-slate-300 px-3 py-3 text-sm text-slate-400">
      未绑定灵魂
    </div>

    <NSpace>
      <NButton @click="openModal">{{ props.modelValue ? '重新选择灵魂' : '选择灵魂' }}</NButton>
      <NButton v-if="props.modelValue" @click="clearSelection">清空绑定</NButton>
    </NSpace>
  </div>

  <NModal v-model:show="showModal" preset="card" title="选择灵魂" style="width: 900px">
    <div class="space-y-4">
      <div class="flex flex-wrap gap-3">
        <NInput
          v-model:value="search"
          placeholder="搜索灵魂名 / 用户名 / 用户显示名"
          clearable
          class="min-w-[280px] flex-1"
          @keyup.enter="loadSouls(true)"
        />
        <NSelect
          v-if="departmentOptions.length > 1"
          v-model:value="selectedDepartmentId"
          :options="departmentOptions"
          clearable
          placeholder="按部门筛选"
          style="width: 220px"
        />
        <NButton type="primary" @click="loadSouls(true)">搜索</NButton>
      </div>

      <NSpin :show="loading">
        <div v-if="!items.length" class="py-10">
          <NEmpty description="没有匹配的灵魂" />
        </div>
        <div v-else class="max-h-[56vh] space-y-2 overflow-auto pr-1">
          <button
            v-for="item in items"
            :key="item.id"
            type="button"
            class="w-full rounded-xl border border-slate-200 px-4 py-3 text-left transition hover:border-sky-300 hover:bg-sky-50"
            @click="pickSoul(item)"
          >
            <div class="flex items-start justify-between gap-3">
              <div class="min-w-0 flex-1">
                <div class="flex items-center gap-2">
                  <span class="truncate font-medium text-slate-900">{{ item.name }}</span>
                  <NTag size="small" :bordered="false">v{{ item.version }}</NTag>
                </div>
                <div class="mt-1 text-xs text-slate-500">
                  用户：{{ item.owner_display_name || item.owner_username || item.owner_id }}
                </div>
                <div class="mt-1 text-xs text-slate-500">
                  部门：{{ item.owner_department_names?.length ? item.owner_department_names.join(' / ') : '未分配部门' }}
                </div>
              </div>
              <div class="shrink-0 text-xs text-slate-400">
                {{ formatDate(item.updated_at) }}
              </div>
            </div>
          </button>
        </div>
      </NSpin>

      <div class="flex items-center justify-between border-t border-slate-200 pt-3">
        <span class="text-xs text-slate-400">第 {{ page }} 页，单页 {{ pageSize }} 条</span>
        <NSpace>
          <NButton :disabled="page <= 1" @click="prevPage">上一页</NButton>
          <NButton :disabled="page * pageSize >= totalCount" @click="nextPage">下一页</NButton>
        </NSpace>
      </div>
    </div>
  </NModal>
</template>
