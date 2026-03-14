<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  NInput,
  NSelect,
  NButton,
  NSpin,
  NEmpty,
  NGrid,
  NGridItem,
  NTag,
  NSpace,
  useMessage,
} from 'naive-ui'
import { listSkills, type SkillListItem } from '../../api/skills'
import SkillCard from '../../components/skill/SkillCard.vue'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import { useResponsive } from '../../composables/useResponsive'
import { useAuthStore } from '../../stores/auth'

const router = useRouter()
const message = useMessage()
const { gridCols } = useResponsive()
const auth = useAuthStore()

const skills = ref<SkillListItem[]>([])
const loading = ref(true)
const searchQuery = ref('')
const selectedCategory = ref<string>('')
const selectedStatus = ref<string>('')

const isAdmin = computed(() => ['superadmin', 'admin'].includes(auth.user?.type ?? ''))

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '技能库' },
]

const categoryOptions = [
  { label: '全部分类', value: '' },
  { label: '工具', value: 'tool' },
  { label: '策略', value: 'strategy' },
  { label: '集成', value: 'integration' },
  { label: '工作流', value: 'workflow' },
]

const statusOptions = [
  { label: '全部状态', value: '' },
  { label: '草稿', value: 'draft' },
  { label: '待审核', value: 'pending_review' },
  { label: '已通过', value: 'approved' },
  { label: '已拒绝', value: 'rejected' },
  { label: '已下架', value: 'deprecated' },
]

const pendingCount = computed(() => skills.value.filter(item => item.latest_release_status === 'pending_review').length)

async function loadSkills() {
  loading.value = true
  try {
    skills.value = await listSkills({
      category: selectedCategory.value || undefined,
      status: isAdmin.value ? selectedStatus.value || undefined : undefined,
      q: searchQuery.value || undefined,
      limit: 100,
    })
  } catch {
    message.error('加载技能列表失败')
  } finally {
    loading.value = false
  }
}

let searchTimer: ReturnType<typeof setTimeout> | null = null
function onSearchInput() {
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => {
    void loadSkills()
  }, 300)
}

onMounted(() => {
  void loadSkills()
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-2 text-sm text-gray-500">
        <span>共 {{ skills.length }} 个技能包</span>
        <NTag v-if="isAdmin" type="warning" size="small">
          {{ pendingCount }} 个 Release 待审核
        </NTag>
      </div>
      <NSpace>
        <NButton v-if="isAdmin" @click="router.push('/skills/review')">
          审核队列
        </NButton>
        <NButton type="primary" @click="router.push('/skills/new')">
          新建技能包
        </NButton>
      </NSpace>
    </div>

    <div
      :class="[
        'grid gap-3',
        isAdmin ? 'md:grid-cols-[minmax(0,1fr)_10rem_10rem]' : 'md:grid-cols-[minmax(0,1fr)_10rem]',
      ]"
    >
      <NInput
        v-model:value="searchQuery"
        placeholder="搜索技能名、描述、slug"
        class="w-full"
        clearable
        @input="onSearchInput"
      />
      <NSelect
        v-model:value="selectedCategory"
        :options="categoryOptions"
        placeholder="全部分类"
        class="w-full"
        @update:value="loadSkills"
      />
      <NSelect
        v-if="isAdmin"
        v-model:value="selectedStatus"
        :options="statusOptions"
        placeholder="全部状态"
        class="w-full"
        @update:value="loadSkills"
      />
    </div>

    <NSpin :show="loading">
      <NEmpty v-if="!loading && skills.length === 0" description="暂无技能包" class="mt-12" />
      <NGrid v-else :cols="gridCols" :x-gap="16" :y-gap="16">
        <NGridItem v-for="skill in skills" :key="skill.id" class="h-full">
          <SkillCard :skill="skill" @click="router.push(`/skills/${skill.id}`)" />
        </NGridItem>
      </NGrid>
    </NSpin>
  </div>
</template>
