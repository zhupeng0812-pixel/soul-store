<script setup lang="ts">
import { onMounted, ref } from 'vue'
import {
  NButton,
  NTag,
  NSpace,
  NSpin,
  NEmpty,
  NSwitch,
  NPopconfirm,
  NModal,
  NInput,
  useMessage,
} from 'naive-ui'
import {
  listInstanceSkills,
  uninstallSkill,
  updateInstanceSkill,
  type InstanceSkillResponse,
} from '../../api/skills'
import SkillInstallDialog from './SkillInstallDialog.vue'

interface Props {
  instanceId: string
}

const props = defineProps<Props>()
const message = useMessage()

const instanceSkills = ref<InstanceSkillResponse[]>([])
const loading = ref(true)
const showInstallDialog = ref(false)
const showConfigModal = ref(false)
const editingSkill = ref<InstanceSkillResponse | null>(null)
const editingConfig = ref('')

const runtimeTagType: Record<string, 'default' | 'info' | 'success' | 'warning' | 'error'> = {
  pending: 'info',
  synced: 'success',
  failed: 'error',
  disabled: 'default',
}

async function load() {
  loading.value = true
  try {
    instanceSkills.value = await listInstanceSkills(props.instanceId)
  } catch {
    message.error('加载实例技能失败')
  } finally {
    loading.value = false
  }
}

async function handleToggleEnabled(instSkill: InstanceSkillResponse) {
  try {
    const updated = await updateInstanceSkill(props.instanceId, instSkill.skill_id, {
      enabled: !instSkill.enabled,
    })
    const index = instanceSkills.value.findIndex(item => item.id === instSkill.id)
    if (index !== -1) instanceSkills.value[index] = updated
  } catch {
    message.error('切换状态失败')
  }
}

async function handleUninstall(instSkill: InstanceSkillResponse) {
  try {
    await uninstallSkill(props.instanceId, instSkill.skill_id)
    instanceSkills.value = instanceSkills.value.filter(item => item.id !== instSkill.id)
    message.success('已卸载')
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '卸载失败')
  }
}

function openConfigModal(instSkill: InstanceSkillResponse) {
  editingSkill.value = instSkill
  editingConfig.value = JSON.stringify(instSkill.config, null, 2)
  showConfigModal.value = true
}

async function saveConfig() {
  if (!editingSkill.value) return
  try {
    const config = JSON.parse(editingConfig.value)
    const updated = await updateInstanceSkill(props.instanceId, editingSkill.value.skill_id, { config })
    const index = instanceSkills.value.findIndex(item => item.id === editingSkill.value?.id)
    if (index !== -1) instanceSkills.value[index] = updated
    message.success('配置已保存')
    showConfigModal.value = false
  } catch (error) {
    if (error instanceof SyntaxError) {
      message.error('JSON 格式错误，请检查')
      return
    }
    message.error('保存配置失败')
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div>
    <div class="mb-3 flex items-center justify-between">
      <span class="text-sm font-medium text-gray-600">已安装 {{ instanceSkills.length }} 个技能</span>
      <NButton type="primary" size="small" @click="showInstallDialog = true">
        安装 / 升级技能
      </NButton>
    </div>

    <NSpin :show="loading">
      <NEmpty v-if="!loading && instanceSkills.length === 0" description="暂未安装任何技能" />
      <div v-else class="flex flex-col gap-3">
        <div
          v-for="item in instanceSkills"
          :key="item.id"
          class="rounded-lg border bg-white px-4 py-3"
        >
          <div class="flex flex-wrap items-start justify-between gap-3">
            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2">
                <span class="font-medium text-gray-800">
                  {{ item.skill?.display_name ?? item.skill_id }}
                </span>
                <NTag size="tiny" :bordered="false">
                  Release v{{ item.release?.version ?? item.skill?.version ?? '-' }}
                </NTag>
                <NTag size="tiny" :type="item.enabled ? 'success' : 'default'">
                  {{ item.enabled ? '启用' : '禁用' }}
                </NTag>
                <NTag size="tiny">{{ item.install_state }}</NTag>
                <NTag
                  v-if="item.runtime_status"
                  size="tiny"
                  :type="runtimeTagType[item.runtime_status] ?? 'default'"
                >
                  运行态 {{ item.runtime_status }}
                </NTag>
              </div>
              <div class="mt-1 text-xs text-gray-500">
                {{ item.skill?.description ?? '暂无描述' }}
              </div>
              <div class="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-400">
                <span v-if="item.last_synced_at">最近同步: {{ new Date(item.last_synced_at).toLocaleString('zh-CN') }}</span>
                <span>安装时间: {{ new Date(item.installed_at).toLocaleString('zh-CN') }}</span>
                <span v-if="item.release_id">release_id: {{ item.release_id }}</span>
              </div>
              <div v-if="item.last_error" class="mt-2 rounded bg-red-50 px-2 py-1 text-xs text-red-600">
                {{ item.last_error }}
              </div>
            </div>

            <NSpace :size="8" align="center">
              <NSwitch
                :value="item.enabled"
                size="small"
                @update:value="handleToggleEnabled(item)"
              />
              <NButton size="tiny" @click="openConfigModal(item)">配置</NButton>
              <NPopconfirm v-if="!item.skill?.is_builtin" @positive-click="handleUninstall(item)">
                <template #trigger>
                  <NButton size="tiny" type="error" ghost>卸载</NButton>
                </template>
                确认卸载「{{ item.skill?.display_name }}」？
              </NPopconfirm>
            </NSpace>
          </div>
        </div>
      </div>
    </NSpin>

    <SkillInstallDialog
      v-model:show="showInstallDialog"
      :instance-id="instanceId"
      @installed="load"
    />

    <NModal
      v-model:show="showConfigModal"
      preset="dialog"
      title="技能配置（JSON）"
      positive-text="保存"
      negative-text="取消"
      @positive-click="saveConfig"
    >
      <NInput
        v-model:value="editingConfig"
        type="textarea"
        :rows="8"
        style="font-family: monospace; font-size: 13px"
        placeholder="{}"
      />
    </NModal>
  </div>
</template>
