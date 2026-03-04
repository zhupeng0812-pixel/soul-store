<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import {
  NInput,
  NSelect,
  NButton,
  NSpin,
  NEmpty,
  NGrid,
  NGridItem,
  useMessage,
} from 'naive-ui'
import { listSkills, type SkillListItem } from '../../api/skills'
import SkillCard from '../../components/skill/SkillCard.vue'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'
import { useResponsive } from '../../composables/useResponsive'

const router = useRouter()
const message = useMessage()
const { gridCols } = useResponsive()

const skills = ref<SkillListItem[]>([])
const loading = ref(true)
const searchQuery = ref('')
const selectedCategory = ref<string | null>(null)

const breadcrumbItems = [
  { label: '总览', path: '/' },
  { label: '技能库' },
]

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const categoryOptions: any[] = [
  { label: '全部', value: null },
  { label: '🔧 工具', value: 'tool' },
  { label: '🧠 策略', value: 'strategy' },
  { label: '🔗 集成', value: 'integration' },
  { label: '⚙️ 工作流', value: 'workflow' },
]

async function loadSkills() {
  loading.value = true
  try {
    skills.value = await listSkills({
      category: selectedCategory.value ?? undefined,
      q: searchQuery.value || undefined,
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
  searchTimer = setTimeout(() => loadSkills(), 400)
}

onMounted(loadSkills)
</script>

<template>
  <div class="flex flex-col gap-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <div class="flex items-center justify-between">
      <h1 class="text-xl font-semibold text-gray-800">技能库</h1>
      <NButton type="primary" @click="router.push('/skills/new')">
        上传技能
      </NButton>
    </div>

    <!-- 筛选栏 -->
    <div class="flex gap-3 flex-wrap">
      <NInput
        v-model:value="searchQuery"
        placeholder="搜索技能名称或描述..."
        class="max-w-xs"
        clearable
        @input="onSearchInput"
      />
      <NSelect
        v-model:value="selectedCategory"
        :options="categoryOptions"
        placeholder="全部分类"
        class="w-40"
        @update:value="loadSkills"
      />
    </div>

    <!-- 技能网格 -->
    <NSpin :show="loading">
      <NEmpty v-if="!loading && skills.length === 0" description="暂无技能" class="mt-12" />
      <NGrid v-else :cols="gridCols" :x-gap="16" :y-gap="16">
        <NGridItem v-for="skill in skills" :key="skill.id">
          <SkillCard :skill="skill" @click="router.push(`/skills/${skill.id}`)" />
        </NGridItem>
      </NGrid>
    </NSpin>
  </div>
</template>
