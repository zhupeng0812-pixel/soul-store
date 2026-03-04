<script setup lang="ts">
import { ref, onMounted } from 'vue'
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
import { listSkills, reviewSkill, type SkillListItem } from '../../api/skills'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const router = useRouter()
const message = useMessage()

const skills = ref<SkillListItem[]>([])
const loading = ref(true)
const showModal = ref(false)
const selectedSkillId = ref('')
const reviewAction = ref<'approve' | 'reject'>('approve')
const reviewNote = ref('')

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '技能库', path: '/skills' },
  { label: '审核队列' },
]

async function load() {
  loading.value = true
  try {
    skills.value = await listSkills({ status: 'pending_review', limit: 100 })
  } catch {
    message.error('加载审核队列失败')
  } finally {
    loading.value = false
  }
}

function openReview(id: string, action: 'approve' | 'reject') {
  selectedSkillId.value = id
  reviewAction.value = action
  reviewNote.value = ''
  showModal.value = true
}

async function handleReview() {
  if (reviewAction.value === 'reject' && !reviewNote.value.trim()) {
    message.warning('拒绝时必须填写审核备注')
    return
  }
  try {
    await reviewSkill(selectedSkillId.value, {
      action: reviewAction.value,
      note: reviewNote.value || undefined,
    })
    message.success(reviewAction.value === 'approve' ? '已通过' : '已拒绝')
    showModal.value = false
    await load()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '操作失败')
  }
}

onMounted(load)
</script>

<template>
  <div class="flex flex-col gap-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold text-gray-800">审核队列</h1>
      <NTag type="warning" size="medium">{{ skills.length }} 待审核</NTag>
    </div>

    <NSpin :show="loading">
      <NEmpty v-if="!loading && skills.length === 0" description="暂无待审核技能" class="mt-12" />
      <div v-else class="flex flex-col gap-3">
        <NCard v-for="skill in skills" :key="skill.id" size="small">
          <div class="flex items-start justify-between gap-4">
            <div class="flex-1 min-w-0">
              <div class="flex items-center gap-2">
                <span class="font-semibold text-gray-800">{{ skill.display_name }}</span>
                <span class="text-sm text-gray-400">v{{ skill.version }}</span>
              </div>
              <div class="mt-1 text-sm text-gray-500 line-clamp-2">{{ skill.description ?? '暂无描述' }}</div>
              <div class="mt-1.5 text-xs text-gray-400">
                <span v-if="skill.requires_bins.length > 0">需要: {{ skill.requires_bins.join(', ') }}</span>
                <span v-if="skill.requires_env.length > 0" class="ml-2">环境变量: {{ skill.requires_env.join(', ') }}</span>
              </div>
            </div>
            <NSpace :size="8" align="center">
              <NButton size="small" @click="router.push(`/skills/${skill.id}`)">查看</NButton>
              <NButton type="success" size="small" @click="openReview(skill.id, 'approve')">通过</NButton>
              <NButton type="error" size="small" @click="openReview(skill.id, 'reject')">拒绝</NButton>
            </NSpace>
          </div>
        </NCard>
      </div>
    </NSpin>

    <NModal
      v-model:show="showModal"
      preset="dialog"
      :title="reviewAction === 'approve' ? '确认通过' : '确认拒绝'"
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
