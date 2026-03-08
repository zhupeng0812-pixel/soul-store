<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import {
  NAlert,
  NButton,
  NCard,
  NCollapse,
  NCollapseItem,
  NDescriptions,
  NDescriptionsItem,
  NDrawer,
  NDrawerContent,
  NEmpty,
  NModal,
  NSpace,
  NSpin,
  NTag,
} from 'naive-ui'
import { getOpenClawInstance } from '../api/openclaw'
import { getShell } from '../api/shells'
import { getSkill } from '../api/skills'
import type { SkillResponse } from '../api/skills'
import { getSoul } from '../api/souls'
import { getTemplate } from '../api/templates'
import { getUserResourceOverview } from '../api/users'
import type {
  OpenClawInstanceResponse,
  ShellResponse,
  SoulResponse,
  TemplateResponse,
  UserListResponse,
  UserResourceOverviewResponse,
  UserResourceSummary,
} from '../types'
import { formatDate } from '../utils/format'

const props = defineProps<{
  show: boolean
  user: UserListResponse | null
  orgName?: string
  departmentText?: string
  roleText?: string
}>()

const emit = defineEmits<{
  'update:show': [value: boolean]
}>()

type ResourceDetailPayload =
  | SoulResponse
  | ShellResponse
  | OpenClawInstanceResponse
  | TemplateResponse
  | SkillResponse
  | null

interface DetailEntry {
  label: string
  value: unknown
}

const loading = ref(false)
const overview = ref<UserResourceOverviewResponse | null>(null)
const loadError = ref('')
const showDetailDrawer = ref(false)
const detailLoading = ref(false)
const detailError = ref('')
const selectedResource = ref<UserResourceSummary | null>(null)
const selectedDetail = ref<ResourceDetailPayload>(null)

const overviewUser = computed(() => overview.value?.user || props.user)
const overviewGroups = computed(() => overview.value?.groups || [])
const totalResourceCount = computed(() => overviewGroups.value.reduce((sum, group) => sum + group.count, 0))
const detailTitle = computed(() => {
  if (!selectedResource.value) return '资源详情'
  return `${resourceTypeLabel(selectedResource.value.resource_type)}详情`
})

watch(
  () => [props.show, props.user?.id] as const,
  ([show, userId]) => {
    if (show && userId) {
      void loadOverview()
    } else if (!show) {
      overview.value = null
      loadError.value = ''
      showDetailDrawer.value = false
      selectedResource.value = null
      selectedDetail.value = null
      detailError.value = ''
    }
  },
  { immediate: true },
)

async function loadOverview() {
  if (!props.user?.id) return
  loading.value = true
  loadError.value = ''
  try {
    overview.value = await getUserResourceOverview(props.user.id)
  } catch (error: unknown) {
    loadError.value = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || '用户资源概览加载失败'
  } finally {
    loading.value = false
  }
}

async function openResourceDetail(item: UserResourceSummary) {
  selectedResource.value = item
  selectedDetail.value = null
  detailError.value = ''
  showDetailDrawer.value = true
  detailLoading.value = true
  try {
    if (item.resource_type === 'soul') {
      selectedDetail.value = await getSoul(item.id)
    } else if (item.resource_type === 'shell') {
      selectedDetail.value = await getShell(item.id)
    } else if (item.resource_type === 'openclaw') {
      selectedDetail.value = await getOpenClawInstance(item.id)
    } else if (item.resource_type === 'template') {
      selectedDetail.value = await getTemplate(item.id)
    } else if (item.resource_type === 'skill') {
      selectedDetail.value = await getSkill(item.id)
    }
  } catch (error: unknown) {
    detailError.value = (error as { response?: { data?: { detail?: string } } })?.response?.data?.detail || '资源详情加载失败'
  } finally {
    detailLoading.value = false
  }
}

function resourceTypeLabel(resourceType: UserResourceSummary['resource_type']) {
  const labels = {
    soul: '灵魂',
    shell: 'Shell',
    openclaw: 'OpenClaw 实例',
    template: '灵魂模板',
    skill: 'Skill',
  } as const
  return labels[resourceType]
}

function statusTagType(status?: string | null) {
  if (!status) return 'default' as const
  if (['active', 'approved', 'connected', 'running', 'healthy', 'open', 'custom'].includes(status)) return 'success' as const
  if (['pending', 'pending_review', 'needs_redeploy', 'unknown', 'public'].includes(status)) return 'warning' as const
  if (['disabled', 'deprecated', 'failed', 'error', 'disabled'].includes(status)) return 'error' as const
  return 'info' as const
}

function maskSensitive(value: unknown): unknown {
  if (Array.isArray(value)) {
    return value.map(maskSensitive)
  }
  if (value && typeof value === 'object') {
    return Object.fromEntries(
      Object.entries(value as Record<string, unknown>).map(([key, child]) => {
        if (/(token|secret|password|api[_-]?key|credential)/i.test(key)) {
          return [key, '***']
        }
        return [key, maskSensitive(child)]
      }),
    )
  }
  return value
}

function toText(value: unknown): string {
  if (value === null || value === undefined || value === '') return '—'
  if (Array.isArray(value)) return value.length ? value.join(', ') : '—'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (typeof value === 'object') return JSON.stringify(maskSensitive(value), null, 2)
  return String(value)
}

const detailEntries = computed(() => {
  const detail = selectedDetail.value
  if (!detail || !selectedResource.value) return [] as DetailEntry[]
  if (selectedResource.value.resource_type === 'soul') {
    const soul = detail as SoulResponse
    return [
      { label: '名称', value: soul.name },
      { label: '版本', value: `v${soul.version}` },
      { label: '可见性', value: soul.visibility },
      { label: '模板', value: soul.template_id },
      { label: '组织', value: soul.org_id },
      { label: '创建时间', value: formatDate(soul.created_at) },
      { label: '更新时间', value: formatDate(soul.updated_at) },
    ]
  }
  if (selectedResource.value.resource_type === 'shell') {
    const shell = detail as ShellResponse
    return [
      { label: '名称', value: shell.name },
      { label: 'Shell 类型', value: shell.shell_type },
      { label: 'Agent 类型', value: shell.agent_type },
      { label: '来源', value: shell.source },
      { label: 'ECS', value: shell.ecs_id },
      { label: '关联灵魂', value: shell.soul_id },
      { label: '状态', value: (shell.health as { status?: string } | undefined)?.status },
      { label: '创建时间', value: formatDate(shell.created_at) },
      { label: '更新时间', value: formatDate(shell.updated_at) },
    ]
  }
  if (selectedResource.value.resource_type === 'openclaw') {
    const instance = detail as OpenClawInstanceResponse
    return [
      { label: '名称', value: instance.name },
      { label: '部署状态', value: instance.deploy_status },
      { label: '镜像', value: instance.image_name || instance.image_id },
      { label: '模型提供商', value: instance.model_provider },
      { label: '模型名称', value: instance.model_name },
      { label: 'Bridge 连接', value: instance.bridge_connected ? '已连接' : '未连接' },
      { label: 'ECS', value: instance.ecs_id },
      { label: '关联灵魂', value: instance.soul_id },
      { label: '创建时间', value: formatDate(instance.created_at) },
      { label: '更新时间', value: formatDate(instance.updated_at) },
    ]
  }
  if (selectedResource.value.resource_type === 'template') {
    const template = detail as TemplateResponse
    return [
      { label: '名称', value: template.name },
      { label: '分类', value: template.category },
      { label: '标签', value: template.tags },
      { label: '使用次数', value: template.usage_count },
      { label: '作者', value: template.author_id },
      { label: '组织', value: template.org_id },
      { label: '创建时间', value: formatDate(template.created_at) },
      { label: '更新时间', value: formatDate(template.updated_at) },
    ]
  }
  const skill = detail as SkillResponse
  return [
    { label: '名称', value: skill.display_name },
    { label: 'Slug', value: skill.slug },
    { label: '分类', value: skill.category },
    { label: '版本', value: skill.version },
    { label: '状态', value: skill.status },
    { label: '标签', value: skill.tags },
    { label: '作者', value: skill.author_id },
    { label: '安装次数', value: skill.install_count },
    { label: '创建时间', value: formatDate(skill.created_at) },
    { label: '更新时间', value: formatDate(skill.updated_at) },
  ]
})

const detailSections = computed(() => {
  const detail = selectedDetail.value
  if (!detail || !selectedResource.value) return []
  if (selectedResource.value.resource_type === 'soul') {
    const soul = detail as SoulResponse
    return [
      { title: 'Soul', content: soul.soul, kind: 'text' },
      { title: 'Identity', content: soul.identity, kind: 'text' },
      { title: 'User', content: soul.user, kind: 'text' },
      { title: 'Agents', content: soul.agents, kind: 'text' },
      { title: 'Bootstrap', content: soul.bootstrap, kind: 'text' },
      { title: 'Tools', content: soul.tools, kind: 'text' },
      { title: 'Heartbeat', content: soul.heartbeat, kind: 'text' },
      { title: 'Memory', content: soul.memory, kind: 'text' },
      { title: '脱敏 JSON', content: JSON.stringify(maskSensitive(soul), null, 2), kind: 'json' },
    ]
  }
  if (selectedResource.value.resource_type === 'template') {
    const template = detail as TemplateResponse
    return [
      { title: 'Description', content: template.description, kind: 'text' },
      { title: 'Soul', content: template.soul, kind: 'text' },
      { title: 'Identity', content: template.identity, kind: 'text' },
      { title: 'User', content: template.user, kind: 'text' },
      { title: 'Agents', content: template.agents, kind: 'text' },
      { title: 'Bootstrap', content: template.bootstrap, kind: 'text' },
      { title: 'Tools', content: template.tools, kind: 'text' },
      { title: 'Heartbeat', content: template.heartbeat, kind: 'text' },
      { title: '脱敏 JSON', content: JSON.stringify(maskSensitive(template), null, 2), kind: 'json' },
    ]
  }
  if (selectedResource.value.resource_type === 'skill') {
    const skill = detail as SkillResponse
    return [
      { title: 'Skill Content', content: skill.skill_content, kind: 'text' },
      { title: 'Extra Files', content: JSON.stringify(maskSensitive(skill.extra_files), null, 2), kind: 'json' },
      { title: '脱敏 JSON', content: JSON.stringify(maskSensitive(skill), null, 2), kind: 'json' },
    ]
  }
  const resource = detail as ShellResponse | OpenClawInstanceResponse
  return [
    { title: 'Provision', content: JSON.stringify(maskSensitive(resource.provision), null, 2), kind: 'json' },
    { title: 'Endpoints', content: JSON.stringify(maskSensitive(resource.endpoints), null, 2), kind: 'json' },
    { title: 'Network', content: JSON.stringify(maskSensitive(resource.network), null, 2), kind: 'json' },
    { title: 'Capabilities', content: JSON.stringify(maskSensitive(resource.capabilities), null, 2), kind: 'json' },
    { title: 'Hardware', content: JSON.stringify(maskSensitive(resource.hardware), null, 2), kind: 'json' },
    { title: 'Health', content: JSON.stringify(maskSensitive(resource.health), null, 2), kind: 'json' },
    { title: '脱敏 JSON', content: JSON.stringify(maskSensitive(resource), null, 2), kind: 'json' },
  ]
})
</script>

<template>
  <NModal
    :show="show"
    preset="card"
    title="用户详情"
    style="width: 1120px; max-width: calc(100vw - 48px)"
    @update:show="(value: boolean) => emit('update:show', value)"
  >
    <div class="max-h-[78vh] space-y-4 overflow-auto pr-1">
      <NCard size="small">
        <div class="flex flex-wrap items-start justify-between gap-4">
          <div class="space-y-2">
            <div class="text-lg font-semibold text-slate-900">
              {{ overviewUser?.display_name || overviewUser?.username || '—' }}
            </div>
            <div class="text-sm text-slate-500">
              用户名：{{ overviewUser?.username || '—' }}
            </div>
            <div class="text-sm text-slate-500">
              组织：{{ orgName || '—' }} · 部门：{{ departmentText || '—' }} · 角色：{{ roleText || '—' }}
            </div>
          </div>
          <NSpace>
            <NTag :bordered="false">{{ overviewUser?.type || '—' }}</NTag>
            <NTag :bordered="false" :type="statusTagType(overviewUser?.status)">
              {{ overviewUser?.status || '—' }}
            </NTag>
            <NTag type="info" :bordered="false">资源 {{ totalResourceCount }}</NTag>
          </NSpace>
        </div>
      </NCard>

      <NAlert v-if="loadError" type="error">{{ loadError }}</NAlert>

      <NSpin :show="loading">
        <div v-if="overview" class="space-y-4">
          <NCard
            v-for="group in overviewGroups"
            :key="group.group_type"
            size="small"
            :title="group.label"
          >
            <template #header-extra>
              <NTag :bordered="false" type="info">{{ group.count }}</NTag>
            </template>

            <div v-if="group.items.length === 0" class="py-6">
              <NEmpty description="暂无资源" />
            </div>
            <div v-else class="overflow-hidden rounded-lg border border-slate-200">
              <div class="grid grid-cols-[minmax(0,2fr)_minmax(0,2fr)_160px_88px] gap-4 bg-slate-50 px-4 py-3 text-xs font-medium text-slate-500">
                <div>名称</div>
                <div>基础信息</div>
                <div>更新时间</div>
                <div class="text-right">操作</div>
              </div>
              <div
                v-for="item in group.items"
                :key="item.id"
                class="grid grid-cols-[minmax(0,2fr)_minmax(0,2fr)_160px_88px] gap-4 border-t border-slate-200 px-4 py-3"
              >
                <div class="min-w-0">
                  <div class="truncate text-sm font-medium text-slate-900">{{ item.name }}</div>
                  <div class="mt-1 text-xs text-slate-400">{{ resourceTypeLabel(item.resource_type) }}</div>
                </div>
                <div class="min-w-0">
                  <div class="truncate text-sm text-slate-600">{{ item.subtitle || '—' }}</div>
                  <div class="mt-1">
                    <NTag
                      v-if="item.status"
                      size="small"
                      :bordered="false"
                      :type="statusTagType(item.status)"
                    >
                      {{ item.status }}
                    </NTag>
                  </div>
                </div>
                <div class="text-sm text-slate-500">
                  {{ formatDate(item.updated_at || item.created_at) }}
                </div>
                <div class="text-right">
                  <NButton size="small" @click="openResourceDetail(item)">详情</NButton>
                </div>
              </div>
            </div>
          </NCard>
        </div>
      </NSpin>
    </div>
  </NModal>

  <NDrawer v-model:show="showDetailDrawer" placement="right" :width="760">
    <NDrawerContent :title="detailTitle" closable>
      <NSpin :show="detailLoading">
        <div class="space-y-4">
          <NAlert v-if="detailError" type="error">{{ detailError }}</NAlert>
          <template v-else-if="selectedDetail && selectedResource">
            <NCard size="small">
              <NDescriptions :column="1" label-placement="left" bordered>
                <NDescriptionsItem
                  v-for="entry in detailEntries"
                  :key="entry.label"
                  :label="entry.label"
                >
                  <span class="whitespace-pre-wrap break-all">{{ toText(entry.value) }}</span>
                </NDescriptionsItem>
              </NDescriptions>
            </NCard>

            <NCollapse :default-expanded-names="detailSections.map((section) => section.title)">
              <NCollapseItem
                v-for="section in detailSections"
                :key="section.title"
                :name="section.title"
              >
                <template #header>
                  <div class="font-medium">{{ section.title }}</div>
                </template>
                <pre
                  v-if="section.kind === 'json'"
                  class="overflow-auto rounded-lg bg-slate-950 p-4 text-xs text-slate-100"
                >{{ section.content || '{}' }}</pre>
                <div
                  v-else
                  class="whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm text-slate-700"
                >{{ section.content || '—' }}</div>
              </NCollapseItem>
            </NCollapse>
          </template>
        </div>
      </NSpin>
    </NDrawerContent>
  </NDrawer>
</template>
