<script setup lang="ts">
import { ref, watch } from 'vue'
import { NModal, NSpin, NEmpty, NTag, useMessage } from 'naive-ui'
import {
  listInstanceSkillCatalog,
  installSkill,
  type InstanceSkillCatalogItem,
} from '../../api/skills'
import SkillCard from './SkillCard.vue'

interface Props {
  show: boolean
  instanceId: string
}

const props = defineProps<Props>()
const emit = defineEmits<{ 'update:show': [boolean]; installed: [] }>()

const message = useMessage()
const catalog = ref<InstanceSkillCatalogItem[]>([])
const loading = ref(false)
const installing = ref<string | null>(null)

async function load() {
  loading.value = true
  try {
    catalog.value = await listInstanceSkillCatalog(props.instanceId)
  } catch {
    message.error('加载技能列表失败')
  } finally {
    loading.value = false
  }
}

async function handleInstall(item: InstanceSkillCatalogItem) {
  installing.value = item.skill.id
  try {
    await installSkill(props.instanceId, {
      release_id: item.latest_approved_release?.id,
      skill_id: item.skill.id,
    })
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

watch(
  () => props.show,
  (show) => {
    if (show) {
      void load()
    }
  },
  { immediate: true },
)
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
      <NEmpty v-if="!loading && catalog.length === 0" description="暂无可安装的技能" />
      <div v-else class="grid gap-3 sm:grid-cols-2">
        <div v-for="item in catalog" :key="item.skill.id" class="space-y-2">
          <SkillCard
            :skill="item.skill"
            :show-actions="true"
            @click="() => {}"
            @install="handleInstall(item)"
          />
          <div class="flex flex-wrap items-center gap-2 px-1">
            <NTag v-if="item.latest_approved_release" size="tiny" type="info">
              Release v{{ item.latest_approved_release.version }}
            </NTag>
            <NTag v-if="item.compatible" size="tiny" type="success">
              兼容
            </NTag>
            <NTag v-else size="tiny" type="warning">
              需补依赖
            </NTag>
            <NTag v-for="bin in item.missing_bins" :key="`bin-${item.skill.id}-${bin}`" size="tiny">
              缺命令: {{ bin }}
            </NTag>
            <NTag v-for="env in item.missing_env" :key="`env-${item.skill.id}-${env}`" size="tiny">
              缺环境变量: {{ env }}
            </NTag>
            <NTag v-if="item.os_mismatch" size="tiny" type="error">
              系统不匹配
            </NTag>
          </div>
        </div>
      </div>
    </NSpin>
  </NModal>
</template>
