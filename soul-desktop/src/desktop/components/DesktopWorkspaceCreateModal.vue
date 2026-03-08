<script setup lang="ts">
import { computed, reactive, watch } from 'vue'
import { NButton, NForm, NFormItem, NInput, NModal, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopWorkspace, DesktopWorkspaceType } from '../types'

const props = defineProps<{
  show: boolean
  workspaceType: DesktopWorkspaceType
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'created', workspace: DesktopWorkspace): void
}>()

const message = useMessage()
const form = reactive({
  localRootPath: '',
  name: '',
  shellName: '',
})

const title = computed(() =>
  props.workspaceType === 'local_shell' ? '新建本地 Shell 工作区' : '新建本地临时工作区',
)

function basename(targetPath: string) {
  return targetPath.split(/[\\/]/).filter(Boolean).pop() || '新工作区'
}

async function pickDirectory() {
  const selected = await desktopApi.app.selectDirectory()
  if (!selected) {
    return
  }
  form.localRootPath = selected
  if (!form.name) {
    form.name = basename(selected)
  }
  if (props.workspaceType === 'local_shell' && !form.shellName) {
    form.shellName = `${form.name} Assistant`
  }
}

async function submit() {
  if (!form.localRootPath || !form.name.trim()) {
    message.error('请先选择目录并填写工作区名称')
    return
  }
  const workspace = await desktopApi.workspaces.create({
    name: form.name.trim(),
    workspaceType: props.workspaceType,
    shellBindingType: props.workspaceType === 'local_shell' ? 'local' : 'none',
    shellName: props.workspaceType === 'local_shell'
      ? (form.shellName.trim() || `${form.name.trim()} Assistant`)
      : null,
    localRootPath: form.localRootPath,
  })
  emit('created', workspace)
  emit('update:show', false)
}

watch(
  () => props.show,
  (visible) => {
    if (!visible) {
      form.localRootPath = ''
      form.name = ''
      form.shellName = ''
    }
  },
)
</script>

<template>
  <NModal
    :show="show"
    preset="card"
    :style="{ width: '560px', maxWidth: 'calc(100vw - 32px)' }"
    :title="title"
    @update:show="emit('update:show', $event)"
  >
    <NForm label-placement="top">
      <NFormItem label="工作区目录">
        <div class="flex gap-2">
          <NInput v-model:value="form.localRootPath" readonly placeholder="选择本地目录" />
          <NButton tertiary @click="pickDirectory">选择目录</NButton>
        </div>
      </NFormItem>
      <NFormItem label="工作区名称">
        <NInput v-model:value="form.name" placeholder="例如：三月活动复盘" />
      </NFormItem>
      <NFormItem v-if="workspaceType === 'local_shell'" label="本地 Shell 名称">
        <NInput v-model:value="form.shellName" placeholder="例如：活动复盘助手" />
      </NFormItem>
      <div class="desktop-panel-muted px-4 py-3 text-sm leading-7 text-[var(--desktop-muted)]">
        <div v-if="workspaceType === 'local_shell'">
          本地 Shell 工作区会在目录下生成 `.soul-shell/`，用于记录长期身份和记忆文件。
        </div>
        <div v-else>
          本地临时工作区适合一次性任务，不会强制创建长期身份。
        </div>
      </div>
    </NForm>
    <template #footer>
      <div class="flex justify-end gap-2">
        <NButton @click="emit('update:show', false)">取消</NButton>
        <NButton type="primary" strong @click="submit">创建工作区</NButton>
      </div>
    </template>
  </NModal>
</template>
