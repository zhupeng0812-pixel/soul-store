<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  NButton,
  NCard,
  NTag,
  NSpace,
  NSpin,
  NEmpty,
  NInput,
  NModal,
  useMessage,
} from 'naive-ui'
import {
  listAllSkillReleases,
  reviewSkillRelease,
  type SkillReleaseResponse,
} from '../../api/skills'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()

const releases = ref<SkillReleaseResponse[]>([])
const loading = ref(true)
const showModal = ref(false)
const selectedReleaseId = ref('')
const reviewAction = ref<'approve' | 'reject'>('approve')
const reviewNote = ref('')

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '技能库', path: '/skills' },
  { label: 'Release 审核队列' },
]

async function load() {
  loading.value = true
  try {
    releases.value = await listAllSkillReleases({ status: 'pending_review', limit: 100 })
  } catch {
    message.error('加载审核队列失败')
  } finally {
    loading.value = false
  }
}

function openReview(releaseId: string, action: 'approve' | 'reject') {
  selectedReleaseId.value = releaseId
  reviewAction.value = action
  reviewNote.value = ''
  showModal.value = true
}

async function handleReview() {
  if (reviewAction.value === 'reject' && !reviewNote.value.trim()) {
    message.warning('拒绝时必须填写审核备注')
    return false
  }
  try {
    await reviewSkillRelease(selectedReleaseId.value, {
      action: reviewAction.value,
      note: reviewNote.value || undefined,
    })
    message.success(reviewAction.value === 'approve' ? '已通过' : '已拒绝')
    showModal.value = false
    await load()
    return true
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '操作失败')
    return false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex justify-end">
      <NTag type="warning" size="medium">{{ releases.length }} 个待审核 Release</NTag>
    </div>

    <NSpin :show="loading">
      <NEmpty v-if="!loading && releases.length === 0" description="暂无待审核 Release" class="mt-12" />
      <div v-else class="flex flex-col gap-3">
        <NCard v-for="release in releases" :key="release.id" size="small">
          <div class="flex items-start justify-between gap-4">
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2">
                <span class="font-semibold text-gray-800">
                  {{ release.skill?.display_name ?? release.skill_id }}
                </span>
                <NTag size="small" type="warning">Release v{{ release.version }}</NTag>
                <NTag size="small">{{ release.skill?.category ?? 'unknown' }}</NTag>
              </div>
              <div class="mt-1 text-sm text-gray-500 line-clamp-2">
                {{ release.skill?.description ?? '暂无描述' }}
              </div>
              <div class="mt-2 text-xs text-gray-400">
                <span>slug: {{ release.skill?.slug ?? '-' }}</span>
                <span class="ml-3">artifact: {{ release.artifact_count }}</span>
                <span class="ml-3">提交时间: {{ new Date(release.created_at).toLocaleString('zh-CN') }}</span>
              </div>
            </div>
            <NSpace :size="8" align="center">
              <NButton
                size="small"
                @click="router.push(`/skills/${release.skill_id}?release=${release.id}`)"
              >
                查看
              </NButton>
              <NButton type="success" size="small" @click="openReview(release.id, 'approve')">
                通过
              </NButton>
              <NButton type="error" size="small" @click="openReview(release.id, 'reject')">
                拒绝
              </NButton>
            </NSpace>
          </div>
        </NCard>
      </div>
    </NSpin>

    <NModal
      v-model:show="showModal"
      preset="dialog"
      :title="reviewAction === 'approve' ? '确认通过 Release' : '确认拒绝 Release'"
      :positive-text="reviewAction === 'approve' ? '通过' : '拒绝'"
      negative-text="取消"
      @positive-click="handleReview"
    >
      <div class="py-2">
        <p class="mb-2 text-sm text-gray-600">
          {{ reviewAction === 'reject' ? '必填：请填写拒绝原因' : '可选：填写审核备注' }}
        </p>
        <NInput
          v-model:value="reviewNote"
          type="textarea"
          :rows="3"
          :placeholder="reviewAction === 'reject' ? '拒绝原因（必填）' : '备注（可选）'"
        />
      </div>
    </NModal>
  </div>
</template>
