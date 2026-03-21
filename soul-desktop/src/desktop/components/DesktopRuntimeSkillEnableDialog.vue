<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { NButton, NCheckbox, NEmpty, NModal, NSpin, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type { DesktopRemoteRuntimeSkillEntry } from '../types'
import DesktopOverflowTooltip from './DesktopOverflowTooltip.vue'

const props = defineProps<{
  show: boolean
  instanceId: string
  targetName?: string | null
}>()

const emit = defineEmits<{
  (e: 'update:show', value: boolean): void
  (e: 'enabled', count: number): void
}>()

const message = useMessage()

const runtimeScopeLabel: Record<string, string> = {
  workspace: '工作区',
  managed: '用户',
  bundled: '随镜像',
}

const loading = ref(false)
const submitting = ref(false)
const runtimeRoot = ref('运行时技能目录')
const configLoaded = ref(true)
const configError = ref('')
const entries = ref<DesktopRemoteRuntimeSkillEntry[]>([])
const selectedSlugs = ref<string[]>([])

const sortedEntries = computed(() =>
  [...entries.value].sort((left, right) => {
    if (left.enabled !== right.enabled) return left.enabled ? -1 : 1
    return left.slug.localeCompare(right.slug, 'zh-CN')
  }),
)

const pendingEntries = computed(() =>
  sortedEntries.value.filter((entry) => !entry.enabled && selectedSlugs.value.includes(entry.slug)),
)

const confirmDisabled = computed(
  () =>
    loading.value
    || submitting.value
    || !props.instanceId
    || !configLoaded.value
    || pendingEntries.value.length === 0,
)

const title = computed(() =>
  props.targetName
    ? `从 ${runtimeRoot.value} 启用技能 · ${props.targetName}`
    : `从 ${runtimeRoot.value} 启用技能`,
)

function resetState() {
  runtimeRoot.value = '运行时技能目录'
  configLoaded.value = true
  configError.value = ''
  entries.value = []
  selectedSlugs.value = []
}

function formatDateTime(value: string | null | undefined) {
  if (!value) return ''
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN')
}

function isSelected(slug: string) {
  return selectedSlugs.value.includes(slug)
}

function updateSelected(slug: string, checked: boolean) {
  const next = new Set(selectedSlugs.value)
  if (checked) next.add(slug)
  else next.delete(slug)
  selectedSlugs.value = Array.from(next)
}

async function loadRuntimeSkills() {
  if (!props.show || !props.instanceId) {
    resetState()
    return
  }
  loading.value = true
  try {
    const snapshot = await desktopApi.cloud.listRuntimeSkills(props.instanceId)
    const availableRoots = (snapshot.roots || []).filter((item) => item.exists)
    runtimeRoot.value = availableRoots.length
      ? availableRoots.map((item) => `${runtimeScopeLabel[item.scope] ?? item.scope} ${item.path}`).join(' / ')
      : snapshot.root || '运行时技能目录'
    configLoaded.value = snapshot.configLoaded
    configError.value = snapshot.configError || ''
    entries.value = snapshot.entries || []
    selectedSlugs.value = snapshot.entries.filter((entry) => entry.enabled).map((entry) => entry.slug)
  } catch (error) {
    resetState()
    message.error(error instanceof Error ? error.message : '加载运行时技能失败')
  } finally {
    loading.value = false
  }
}

async function submit() {
  if (confirmDisabled.value) return
  const nextEntries = [...pendingEntries.value]
  submitting.value = true
  try {
    for (const entry of nextEntries) {
      await desktopApi.cloud.updateRuntimeSkill(props.instanceId, entry.slug, { enabled: true })
    }
    message.success('配置已写入，需重启实例才能确保生效')
    emit('enabled', nextEntries.length)
    emit('update:show', false)
  } catch (error) {
    message.error(error instanceof Error ? error.message : '启用技能失败')
  } finally {
    submitting.value = false
  }
}

watch(
  [() => props.show, () => props.instanceId],
  ([visible]) => {
    if (!visible) {
      resetState()
      return
    }
    void loadRuntimeSkills()
  },
  { immediate: true },
)
</script>

<template>
  <NModal
    :show="show"
    preset="card"
    :style="{ width: '760px', maxWidth: 'calc(100vw - 32px)' }"
    :title="title"
    @update:show="emit('update:show', $event)"
  >
    <div class="text-sm leading-7 text-[var(--desktop-muted)]">
      这里只处理当前实例在 {{ runtimeRoot }} 中已经发现的技能。勾选后会把对应技能写成
      <code>enabled: true</code>，不会安装文件，也不会校验环境依赖。配置写入后，需重启实例才能确保生效。
    </div>

    <div
      v-if="!configLoaded"
      class="mt-4 rounded-2xl bg-amber-50 px-4 py-3 text-sm leading-7 text-amber-900"
    >
      当前实例运行时配置不可用，暂时无法启用技能。
      <span v-if="configError" class="mt-1 block text-xs leading-6 text-amber-800">{{ configError }}</span>
    </div>

    <NSpin :show="loading" class="mt-4 block min-h-[220px]">
      <NEmpty
        v-if="!loading && sortedEntries.length === 0"
        description="当前运行时技能目录下没有可展示的技能"
        class="mt-10"
      />

      <div v-else class="flex flex-col gap-3">
        <article
          v-for="entry in sortedEntries"
          :key="entry.slug"
          class="rounded-2xl border border-[var(--desktop-border)] bg-[var(--desktop-panel-strong)] px-4 py-4"
        >
          <div class="flex items-start gap-3">
            <NCheckbox
              :checked="isSelected(entry.slug)"
              :disabled="entry.enabled || submitting"
              @update:checked="updateSelected(entry.slug, $event)"
            />

            <div class="min-w-0 flex-1">
              <div class="flex flex-wrap items-center gap-2">
                <DesktopOverflowTooltip
                  class="truncate text-[15px] font-semibold text-[var(--desktop-text)]"
                  :content="entry.slug"
                >
                  {{ entry.slug }}
                </DesktopOverflowTooltip>
                <NTag size="small" :type="entry.enabled ? 'success' : 'default'">
                  {{ entry.enabled ? '已启用' : '未启用' }}
                </NTag>
                <NTag size="small" :bordered="false">
                  {{ runtimeScopeLabel[entry.scope] ?? entry.scope }}
                </NTag>
                <NTag v-if="!entry.enabled && isSelected(entry.slug)" size="small" type="info">
                  待启用
                </NTag>
              </div>

              <div
                v-if="entry.description"
                class="mt-2 text-sm leading-7 text-[var(--desktop-muted)]"
              >
                {{ entry.description }}
              </div>

              <div class="mt-3 flex flex-wrap gap-2 text-xs text-[var(--desktop-soft)]">
                <span>路径 {{ entry.path }}</span>
                <span v-if="entry.updatedAt">目录更新 {{ formatDateTime(entry.updatedAt) }}</span>
              </div>
            </div>
          </div>
        </article>
      </div>
    </NSpin>

    <template #footer>
      <div class="flex flex-wrap items-center justify-between gap-3">
        <div class="text-xs text-[var(--desktop-muted)]">
          {{ pendingEntries.length ? `本次将写入 ${pendingEntries.length} 个技能的启用配置` : '请选择要启用的技能' }}
        </div>
        <div class="flex justify-end gap-2">
          <NButton :disabled="submitting" @click="emit('update:show', false)">取消</NButton>
          <NButton
            type="primary"
            strong
            :loading="submitting"
            :disabled="confirmDisabled"
            @click="submit"
          >
            写入配置
          </NButton>
        </div>
      </div>
    </template>
  </NModal>
</template>
