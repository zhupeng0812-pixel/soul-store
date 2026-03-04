<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { NModal, NCard, NButton, NSpin, NEmpty, NSpace, useMessage } from 'naive-ui'
import { listSkills, installSkill, type SkillListItem } from '../../api/skills'
import SkillCard from './SkillCard.vue'

interface Props {
  show: boolean
  instanceId: string
}

const props = defineProps<Props>()
const emit = defineEmits<{ 'update:show': [boolean]; installed: [] }>()

const message = useMessage()
const skills = ref<SkillListItem[]>([])
const loading = ref(false)
const installing = ref<string | null>(null)

async function load() {
  loading.value = true
  try {
    skills.value = await listSkills({ status: 'approved', limit: 100 })
  } catch {
    message.error('加载技能列表失败')
  } finally {
    loading.value = false
  }
}

async function handleInstall(skillId: string) {
  installing.value = skillId
  try {
    await installSkill(props.instanceId, { skill_id: skillId })
    message.success('安装成功')
    emit('installed')
    emit('update:show', false)
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string | Record<string, unknown> } } }
    const detail = err.response?.data?.detail
    if (typeof detail === 'object' && detail !== null) {
      const d = detail as { message?: string; missing_bins?: string[]; missing_env?: string[] }
      let msg = d.message ?? '安装失败'
      if (d.missing_bins?.length) msg += `，缺少命令: ${d.missing_bins.join(', ')}`
      if (d.missing_env?.length) msg += `，缺少环境变量: ${d.missing_env.join(', ')}`
      message.error(msg)
    } else {
      message.error(typeof detail === 'string' ? detail : '安装失败')
    }
  } finally {
    installing.value = null
  }
}

onMounted(load)
</script>

<template>
  <NModal
    :show="show"
    title="安装技能"
    preset="card"
    style="width: 700px; max-width: 95vw"
    @update:show="emit('update:show', $event)"
  >
    <NSpin :show="loading">
      <NEmpty v-if="!loading && skills.length === 0" description="暂无可安装的技能" />
      <div v-else class="grid gap-3 sm:grid-cols-2">
        <div v-for="skill in skills" :key="skill.id">
          <SkillCard
            :skill="skill"
            :show-actions="true"
            @click="() => {}"
            @install="handleInstall(skill.id)"
          />
        </div>
      </div>
    </NSpin>
  </NModal>
</template>
