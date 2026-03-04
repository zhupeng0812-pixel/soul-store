<script setup lang="ts">
import { ref, onMounted } from 'vue'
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

async function load() {
  loading.value = true
  try {
    instanceSkills.value = await listInstanceSkills(props.instanceId)
  } catch {
    message.error('加载技能列表失败')
  } finally {
    loading.value = false
  }
}

async function handleToggleEnabled(instSkill: InstanceSkillResponse) {
  try {
    const updated = await updateInstanceSkill(props.instanceId, instSkill.skill_id, {
      enabled: !instSkill.enabled,
    })
    const idx = instanceSkills.value.findIndex(s => s.id === instSkill.id)
    if (idx !== -1) instanceSkills.value[idx] = updated
  } catch {
    message.error('切换状态失败')
  }
}

async function handleUninstall(instSkill: InstanceSkillResponse) {
  try {
    await uninstallSkill(props.instanceId, instSkill.skill_id)
    instanceSkills.value = instanceSkills.value.filter(s => s.id !== instSkill.id)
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
    const idx = instanceSkills.value.findIndex(s => s.id === editingSkill.value!.id)
    if (idx !== -1) instanceSkills.value[idx] = updated
    message.success('配置已保存')
    showConfigModal.value = false
  } catch (e) {
    if (e instanceof SyntaxError) {
      message.error('JSON 格式错误，请检查')
    } else {
      message.error('保存配置失败')
    }
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="mb-3 flex items-center justify-between">
      <span class="text-sm font-medium text-gray-600">已安装 {{ instanceSkills.length }} 个技能</span>
      <NButton type="primary" size="small" @click="showInstallDialog = true">
        安装技能
      </NButton>
    </div>

    <NSpin :show="loading">
      <NEmpty v-if="!loading && instanceSkills.length === 0" description="暂未安装任何技能" />
      <div v-else class="flex flex-col gap-2">
        <div
          v-for="is in instanceSkills"
          :key="is.id"
          class="flex items-center justify-between rounded-lg border bg-white px-4 py-3"
        >
          <div class="flex-1 min-w-0">
            <div class="flex items-center gap-2">
              <span class="font-medium text-gray-800">{{ is.skill?.display_name ?? is.skill_id }}</span>
              <span class="text-sm text-gray-400" v-if="is.skill">v{{ is.skill.version }}</span>
              <NTag v-if="is.skill?.is_builtin" type="info" size="tiny">内置</NTag>
              <NTag :type="is.enabled ? 'success' : 'default'" size="tiny">
                {{ is.enabled ? '启用' : '禁用' }}
              </NTag>
            </div>
            <div class="mt-0.5 text-xs text-gray-400">
              {{ is.skill?.description ?? '' }}
            </div>
          </div>

          <NSpace :size="8" align="center">
            <NSwitch
              :value="is.enabled"
              size="small"
              @update:value="handleToggleEnabled(is)"
            />
            <NButton size="tiny" @click="openConfigModal(is)">配置</NButton>
            <NPopconfirm
              v-if="!is.skill?.is_builtin"
              @positive-click="handleUninstall(is)"
            >
              <template #trigger>
                <NButton size="tiny" type="error" ghost>卸载</NButton>
              </template>
              确认卸载「{{ is.skill?.display_name }}」？
            </NPopconfirm>
          </NSpace>
        </div>
      </div>
    </NSpin>

    <!-- 安装弹窗 -->
    <SkillInstallDialog
      v-model:show="showInstallDialog"
      :instance-id="instanceId"
      @installed="load"
    />

    <!-- 配置弹窗 -->
    <NModal v-model:show="showConfigModal" preset="dialog" title="技能配置（JSON）"
      positive-text="保存" negative-text="取消"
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
