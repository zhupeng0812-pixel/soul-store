<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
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
import { Marked } from 'marked'
import {
  getSkill,
  listSkillReleases,
  submitReview,
  reviewSkill,
  deprecateSkill,
  restoreSkill,
  deleteSkill,
  type SkillReleaseResponse,
  type SkillResponse,
} from '../../api/skills'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()
const dialog = useDialog()
const marked = new Marked()

const skillId = route.params.id as string
const skill = ref<SkillResponse | null>(null)
const releases = ref<SkillReleaseResponse[]>([])
const loading = ref(true)
const showReviewModal = ref(false)
const reviewAction = ref<'approve' | 'reject'>('approve')
const reviewNote = ref('')

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: '技能库', path: '/skills' },
  { label: skill.value?.display_name ?? '...' },
])

const statusColor: Record<string, 'success' | 'warning' | 'error' | 'default' | 'info'> = {
  approved: 'success',
  pending_review: 'warning',
  rejected: 'error',
  deprecated: 'default',
  draft: 'info',
}

const renderedContent = computed(() => {
  if (!skill.value?.skill_content) return ''
  try {
    return marked.parse(skill.value.skill_content) as string
  } catch {
    return skill.value.skill_content
  }
})

async function load() {
  loading.value = true
  try {
    const [skillDetail, releaseItems] = await Promise.all([
      getSkill(skillId),
      listSkillReleases(skillId),
    ])
    skill.value = skillDetail
    releases.value = releaseItems
  } catch {
    message.error('加载技能详情失败')
  } finally {
    loading.value = false
  }
}

const releaseColumns = [
  {
    title: '版本',
    key: 'version',
    render: (row: SkillReleaseResponse) => `v${row.version}`,
  },
  {
    title: '状态',
    key: 'release_status',
    render: (row: SkillReleaseResponse) => row.release_status,
  },
  {
    title: '发布时间',
    key: 'published_at',
    render: (row: SkillReleaseResponse) => row.published_at ? new Date(row.published_at).toLocaleString('zh-CN') : '-',
  },
  {
    title: '工件',
    key: 'artifact_count',
    render: (row: SkillReleaseResponse) => `${row.artifact_count} 个`,
  },
]

async function handleSubmitReview() {
  try {
    skill.value = await submitReview(skillId)
    await load()
    message.success('已提交审核')
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '提交审核失败')
  }
}

async function handleReview() {
  if (reviewAction.value === 'reject' && !reviewNote.value.trim()) {
    message.warning('拒绝时必须填写审核备注')
    return
  }
  try {
    skill.value = await reviewSkill(skillId, {
      action: reviewAction.value,
      note: reviewNote.value || undefined,
    })
    await load()
    message.success(reviewAction.value === 'approve' ? '已通过审核' : '已拒绝')
    showReviewModal.value = false
    reviewNote.value = ''
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '审核操作失败')
  }
}

async function handleDeprecate() {
  dialog.warning({
    title: '确认下架',
    content: '下架后普通用户将无法看到此技能，确认继续？',
    positiveText: '下架',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        skill.value = await deprecateSkill(skillId)
        await load()
        message.success('已下架')
      } catch {
        message.error('下架失败')
      }
    },
  })
}

async function handleRestore() {
  try {
    skill.value = await restoreSkill(skillId)
    await load()
    message.success('已恢复上架')
  } catch {
    message.error('恢复失败')
  }
}

async function handleDelete() {
  dialog.error({
    title: '确认删除',
    content: `确定要删除技能「${skill.value?.display_name}」吗？此操作不可撤销。`,
    positiveText: '删除',
    negativeText: '取消',
    onPositiveClick: async () => {
      try {
        await deleteSkill(skillId)
        message.success('已删除')
        router.push('/skills')
      } catch {
        message.error('删除失败')
      }
    },
  })
}

onMounted(load)
</script>

<template>
  <div class="flex flex-col gap-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NSpin :show="loading">
      <div v-if="skill" class="grid gap-4 lg:grid-cols-[1fr_280px]">
        <!-- 左侧：SKILL.md 内容 -->
        <div class="flex flex-col gap-4">
          <NCard title="技能内容" size="small">
            <template #header-extra>
              <NSpace :size="8">
                <NTag :type="statusColor[skill.status] ?? 'default'" size="small">
                  {{ skill.status }}
                </NTag>
                <NTag v-if="skill.is_builtin" type="info" size="small">内置</NTag>
              </NSpace>
            </template>
            <div class="prose prose-sm max-w-none" v-html="renderedContent" />
          </NCard>

          <NCard title="Release 历史" size="small">
            <NDataTable
              :columns="releaseColumns"
              :data="releases"
              :pagination="false"
              :bordered="false"
              size="small"
            />
          </NCard>
        </div>

        <!-- 右侧信息栏 -->
        <div class="flex flex-col gap-3">
          <NCard size="small" title="基本信息">
            <NDescriptions :column="1" size="small" label-placement="left">
              <NDescriptionsItem label="Slug">{{ skill.slug }}</NDescriptionsItem>
              <NDescriptionsItem label="版本">v{{ skill.version }}</NDescriptionsItem>
              <NDescriptionsItem label="分类">{{ skill.category }}</NDescriptionsItem>
              <NDescriptionsItem label="安装数">{{ skill.install_count }} 次</NDescriptionsItem>
              <NDescriptionsItem v-if="skill.requires_bins.length > 0" label="需要命令">
                {{ skill.requires_bins.join(', ') }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="skill.requires_env.length > 0" label="环境变量">
                {{ skill.requires_env.join(', ') }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="skill.requires_os.length > 0" label="系统要求">
                {{ skill.requires_os.join(', ') }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="skill.reviewed_at" label="审核时间">
                {{ new Date(skill.reviewed_at).toLocaleString('zh-CN') }}
              </NDescriptionsItem>
              <NDescriptionsItem v-if="skill.review_note" label="审核备注">
                {{ skill.review_note }}
              </NDescriptionsItem>
            </NDescriptions>
          </NCard>

          <!-- 操作区 -->
          <NCard size="small" title="操作">
            <NSpace vertical :size="8">
              <!-- 编辑（draft/rejected 状态） -->
              <NButton
                v-if="skill.status === 'draft' || skill.status === 'rejected'"
                block
                @click="router.push(`/skills/${skillId}/edit`)"
              >
                编辑
              </NButton>

              <!-- 提交审核 -->
              <NButton
                v-if="skill.status === 'draft' || skill.status === 'rejected'"
                type="primary"
                block
                @click="handleSubmitReview"
              >
                提交审核
              </NButton>

              <!-- 审核通过/拒绝（admin） -->
              <template v-if="skill.status === 'pending_review'">
                <NButton
                  type="success"
                  block
                  @click="() => { reviewAction = 'approve'; reviewNote = ''; showReviewModal = true }"
                >
                  通过审核
                </NButton>
                <NButton
                  type="error"
                  block
                  @click="() => { reviewAction = 'reject'; reviewNote = ''; showReviewModal = true }"
                >
                  拒绝
                </NButton>
              </template>

              <!-- 下架/恢复 -->
              <NButton
                v-if="skill.status === 'approved'"
                type="warning"
                block
                @click="handleDeprecate"
              >
                下架
              </NButton>
              <NButton
                v-if="skill.status === 'deprecated'"
                type="primary"
                block
                @click="handleRestore"
              >
                重新上架
              </NButton>

              <!-- 删除（仅 draft） -->
              <NButton
                v-if="skill.status === 'draft' && !skill.is_builtin"
                type="error"
                block
                ghost
                @click="handleDelete"
              >
                删除
              </NButton>
            </NSpace>
          </NCard>
        </div>
      </div>
    </NSpin>

    <!-- 审核弹窗 -->
    <NModal v-model:show="showReviewModal" preset="dialog"
      :title="reviewAction === 'approve' ? '通过审核' : '拒绝审核'"
      :positive-text="reviewAction === 'approve' ? '通过' : '拒绝'"
      :negative-text="'取消'"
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
