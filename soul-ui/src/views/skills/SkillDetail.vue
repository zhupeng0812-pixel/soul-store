<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NButton,
  NCard,
  NDataTable,
  NTag,
  NSpace,
  NDescriptions,
  NDescriptionsItem,
  NSpin,
  NInput,
  NModal,
  useMessage,
  useDialog,
} from 'naive-ui'
import type { DataTableColumns } from 'naive-ui'
import { Marked } from 'marked'
import {
  deprecateSkill,
  deleteSkill,
  getSkill,
  listSkillReleases,
  restoreSkill,
  reviewSkillRelease,
  submitSkillReleaseReview,
  type SkillReleaseResponse,
  type SkillResponse,
} from '../../api/skills'
import { apiClient } from '../../api/client'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const marked = new Marked()

const skillId = route.params.id as string
const skill = ref<SkillResponse | null>(null)
const releases = ref<SkillReleaseResponse[]>([])
const selectedReleaseId = ref<string | null>(null)
const loading = ref(true)
const showReviewModal = ref(false)
const reviewAction = ref<'approve' | 'reject'>('approve')
const reviewNote = ref('')

const statusColor: Record<string, 'success' | 'warning' | 'error' | 'default' | 'info'> = {
  approved: 'success',
  pending_review: 'warning',
  rejected: 'error',
  deprecated: 'default',
  draft: 'info',
}

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: '技能库', path: '/skills' },
  { label: skill.value?.display_name ?? '...' },
])

const selectedRelease = computed(() => {
  if (!selectedReleaseId.value) return releases.value[0] ?? null
  return releases.value.find(item => item.id === selectedReleaseId.value) ?? releases.value[0] ?? null
})

const canEditSelectedRelease = computed(() => {
  if (!skill.value || !selectedRelease.value) return false
  return (
    selectedRelease.value.id === skill.value.latest_release_id &&
    ['draft', 'rejected'].includes(selectedRelease.value.release_status)
  )
})

const canSubmitSelectedRelease = computed(() => {
  return ['draft', 'rejected'].includes(selectedRelease.value?.release_status ?? '')
})

const canReviewSelectedRelease = computed(() => {
  return selectedRelease.value?.release_status === 'pending_review'
})

const selectedReleaseArtifact = computed(() => {
  const release = selectedRelease.value
  if (!release) return null
  return release.artifacts.find(item => item.artifact_type === 'main_bundle') ?? release.artifacts[0] ?? null
})

const canDownloadSelectedRelease = computed(() => {
  return Boolean(selectedRelease.value && selectedReleaseArtifact.value && (selectedReleaseArtifact.value.download_url || selectedReleaseArtifact.value.download_path))
})

const renderedContent = computed(() => {
  const content = selectedRelease.value?.skill_content_snapshot ?? skill.value?.skill_content ?? ''
  if (!content) return ''
  try {
    return marked.parse(content) as string
  } catch {
    return content
  }
})

const releaseColumns = computed<DataTableColumns<SkillReleaseResponse>>(() => [
  {
    title: 'Release',
    key: 'version',
    render: row => `v${row.version}`,
  },
  {
    title: '状态',
    key: 'release_status',
    render: row => row.release_status,
  },
  {
    title: '发布时间',
    key: 'published_at',
    render: row => (row.published_at ? new Date(row.published_at).toLocaleString('zh-CN') : '-'),
  },
  {
    title: 'Artifact',
    key: 'artifact_count',
    render: row => `${row.artifact_count} 个`,
  },
])

function syncSelectedRelease(nextId?: string | null) {
  const fallback = skill.value?.latest_release_id ?? releases.value[0]?.id ?? null
  selectedReleaseId.value = nextId ?? fallback
  void router.replace({
    path: route.path,
    query: selectedReleaseId.value ? { ...route.query, release: selectedReleaseId.value } : { ...route.query },
  })
}

async function load() {
  loading.value = true
  try {
    const [skillDetail, releaseItems] = await Promise.all([
      getSkill(skillId),
      listSkillReleases(skillId),
    ])
    skill.value = skillDetail
    releases.value = releaseItems
    const releaseFromQuery = typeof route.query.release === 'string' ? route.query.release : null
    syncSelectedRelease(releaseFromQuery)
  } catch {
    message.error('加载技能详情失败')
  } finally {
    loading.value = false
  }
}

function openReview(action: 'approve' | 'reject') {
  reviewAction.value = action
  reviewNote.value = ''
  showReviewModal.value = true
}

async function handleSubmitReview() {
  if (!selectedRelease.value) return
  try {
    await submitSkillReleaseReview(selectedRelease.value.id)
    message.success('已提交 Release 审核')
    await load()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '提交审核失败')
  }
}

async function handleReview() {
  if (!selectedRelease.value) return false
  if (reviewAction.value === 'reject' && !reviewNote.value.trim()) {
    message.warning('拒绝时必须填写审核备注')
    return false
  }
  try {
    await reviewSkillRelease(selectedRelease.value.id, {
      action: reviewAction.value,
      note: reviewNote.value || undefined,
    })
    message.success(reviewAction.value === 'approve' ? '已通过审核' : '已拒绝')
    showReviewModal.value = false
    reviewNote.value = ''
    await load()
    return true
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '审核操作失败')
    return false
  }
}

async function handleDeprecate() {
  dialog.warning({
    title: '确认下架',
    content: '下架后普通用户将无法在技能目录中看到该技能包及其已上架 Release。',
    positiveText: '下架',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deprecateSkill(skillId)
        message.success('已下架')
        await load()
      } catch {
        message.error('下架失败')
      }
    },
  })
}

async function handleRestore() {
  try {
    await restoreSkill(skillId)
    message.success('已恢复上架')
    await load()
  } catch {
    message.error('恢复失败')
  }
}

async function handleDelete() {
  dialog.error({
    title: '确认删除',
    content: `确定删除技能包「${skill.value?.display_name}」吗？此操作不可撤销。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteSkill(skillId)
        message.success('已删除')
        await router.push('/skills')
      } catch {
        message.error('删除失败')
      }
    },
  })
}

function buildDownloadFilename() {
  const rawName = skill.value?.display_name?.trim() || skill.value?.slug || 'skill'
  const safeName = rawName.replace(/[\\/:*?"<>|]/g, '-').replace(/\s+/g, '-')
  const version = selectedRelease.value?.version?.trim() || 'latest'
  const timestamp = new Date()
    .toLocaleString('sv-SE', { hour12: false })
    .replace(/[-: ]/g, '')
  return `${safeName}-${version}-${timestamp}.zip`
}

function triggerBrowserDownload(url: string, filename?: string) {
  const anchor = document.createElement('a')
  anchor.href = url
  if (filename) anchor.download = filename
  anchor.rel = 'noopener'
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
}

async function handleDownloadSelectedRelease() {
  if (!selectedRelease.value || !selectedReleaseArtifact.value) {
    message.warning('当前 Release 没有可下载的技能包')
    return
  }

  const filename = buildDownloadFilename()
  try {
    if (selectedReleaseArtifact.value.download_url) {
      triggerBrowserDownload(selectedReleaseArtifact.value.download_url, filename)
      return
    }

    if (!selectedReleaseArtifact.value.download_path) {
      message.warning('当前 Release 没有可下载的技能包')
      return
    }

    const response = await apiClient.get(selectedReleaseArtifact.value.download_path, {
      responseType: 'blob',
    })
    const blobUrl = URL.createObjectURL(response.data)
    triggerBrowserDownload(blobUrl, filename)
    window.setTimeout(() => URL.revokeObjectURL(blobUrl), 1000)
  } catch {
    message.error('下载技能包失败')
  }
}

function releaseRowProps(row: SkillReleaseResponse) {
  return {
    style: row.id === selectedRelease.value?.id ? 'background: #f8fafc;' : '',
    onClick: () => syncSelectedRelease(row.id),
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NSpin :show="loading">
      <div v-if="skill" class="grid gap-4 lg:grid-cols-[1fr_320px]">
        <div class="flex flex-col gap-4">
          <NCard size="small" title="当前 Release 内容">
            <template #header-extra>
              <NSpace :size="8">
                <NTag :type="statusColor[skill.status] ?? 'default'" size="small">
                  包 {{ skill.status }}
                </NTag>
                <NTag v-if="selectedRelease" :type="statusColor[selectedRelease.release_status] ?? 'default'" size="small">
                  Release {{ selectedRelease.release_status }}
                </NTag>
                <NTag v-if="selectedRelease" size="small" :bordered="false">
                  v{{ selectedRelease.version }}
                </NTag>
              </NSpace>
            </template>
            <div class="prose prose-sm max-w-none" v-html="renderedContent" />
          </NCard>

          <NCard size="small" title="Release 历史">
            <NDataTable
              :columns="releaseColumns"
              :data="releases"
              :pagination="false"
              :bordered="false"
              size="small"
              :row-props="releaseRowProps"
            />
          </NCard>
        </div>

        <div class="flex flex-col gap-3">
          <NCard size="small" title="技能包">
            <NDescriptions :column="1" size="small" label-placement="left">
              <NDescriptionsItem label="Slug">{{ skill.slug }}</NDescriptionsItem>
              <NDescriptionsItem label="分类">{{ skill.category }}</NDescriptionsItem>
              <NDescriptionsItem label="可见性">{{ skill.visibility }}</NDescriptionsItem>
              <NDescriptionsItem label="来源">{{ skill.source_type }}</NDescriptionsItem>
              <NDescriptionsItem label="安装数">{{ skill.install_count }} 次</NDescriptionsItem>
              <NDescriptionsItem v-if="skill.latest_approved_release" label="当前上架">
                v{{ skill.latest_approved_release.version }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="skill.review_note" label="包审核备注">
                {{ skill.review_note }}
              </NDescriptionsItem>
            </NDescriptions>
          </NCard>

          <NCard v-if="selectedRelease" size="small" title="选中 Release">
            <NDescriptions :column="1" size="small" label-placement="left">
              <NDescriptionsItem label="版本">v{{ selectedRelease.version }}</NDescriptionsItem>
              <NDescriptionsItem label="状态">{{ selectedRelease.release_status }}</NDescriptionsItem>
              <NDescriptionsItem label="Artifact">{{ selectedRelease.artifact_count }}</NDescriptionsItem>
              <NDescriptionsItem v-if="selectedRelease.published_at" label="发布时间">
                {{ new Date(selectedRelease.published_at).toLocaleString('zh-CN') }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="selectedRelease.review_note" label="审核备注">
                {{ selectedRelease.review_note }}
              </NDescriptionsItem>
            </NDescriptions>
          </NCard>

          <NCard size="small" title="操作">
            <NSpace vertical :size="8">
              <NButton v-if="canEditSelectedRelease" block @click="router.push(`/skills/${skillId}/edit?release=${selectedRelease?.id}`)">
                编辑当前 Draft Release
              </NButton>

              <NButton v-else block @click="router.push(`/skills/${skillId}/edit`)">
                新建 Release
              </NButton>

              <NButton
                v-if="canSubmitSelectedRelease"
                type="primary"
                block
                @click="handleSubmitReview"
              >
                提交选中 Release 审核
              </NButton>

              <template v-if="canReviewSelectedRelease">
                <NButton type="success" block @click="openReview('approve')">
                  通过选中 Release
                </NButton>
                <NButton type="error" block @click="openReview('reject')">
                  拒绝选中 Release
                </NButton>
              </template>

              <NButton
                v-if="skill.status === 'approved'"
                type="warning"
                block
                @click="handleDeprecate"
              >
                下架技能包
              </NButton>
              <NButton
                v-if="skill.status === 'deprecated'"
                type="primary"
                block
                @click="handleRestore"
              >
                恢复技能包
              </NButton>
              <NButton
                v-if="canDownloadSelectedRelease"
                block
                @click="handleDownloadSelectedRelease"
              >
                下载选中 Release 技能包
              </NButton>
              <NButton
                v-if="skill.status === 'draft' && !skill.is_builtin"
                type="error"
                block
                ghost
                @click="handleDelete"
              >
                删除技能包
              </NButton>
            </NSpace>
          </NCard>
        </div>
      </div>
    </NSpin>

    <NModal
      v-model:show="showReviewModal"
      preset="dialog"
      :title="reviewAction === 'approve' ? '通过 Release 审核' : '拒绝 Release 审核'"
      :positive-text="reviewAction === 'approve' ? '通过' : '拒绝'"
      negative-text="取消"
      @positive-click="handleReview"
    >
      <div class="py-2">
        <p class="mb-2 text-sm text-gray-600">
          {{ reviewAction === 'approve' ? '可选：填写审核备注' : '必填：请填写拒绝原因' }}
        </p>
        <NInput
          v-model:value="reviewNote"
          type="textarea"
          :rows="3"
          :placeholder="reviewAction === 'reject' ? '请填写拒绝原因（必填）' : '审核备注（可选）'"
        />
      </div>
    </NModal>
  </div>
</template>
