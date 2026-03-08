<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { NButton, NCard, NEmpty, NInput, NSelect, NTag, useMessage } from 'naive-ui'
import { desktopApi } from '../api/desktop'
import type {
  DesktopRemoteInstanceSkill,
  DesktopRemoteSkillCatalogItem,
  DesktopRemoteWorkspaceSummary,
} from '../types'

const message = useMessage()
const loading = ref(false)
const query = ref('')
const cloudLoggedIn = ref(false)
const remoteWorkspaces = ref<DesktopRemoteWorkspaceSummary[]>([])
const selectedInstanceId = ref('')
const skillCatalog = ref<DesktopRemoteSkillCatalogItem[]>([])
const instanceSkills = ref<DesktopRemoteInstanceSkill[]>([])

const instanceOptions = computed(() =>
  remoteWorkspaces.value.map((item) => ({
    label: item.workspace.name,
    value: item.workspace.remoteInstanceId || '',
  })),
)

const installedSkillIds = computed(() => new Set(instanceSkills.value.map((item) => item.skillId)))

async function load() {
  loading.value = true
  try {
    const session = await desktopApi.cloud.getSession()
    cloudLoggedIn.value = session.loggedIn
    if (!session.loggedIn) {
      remoteWorkspaces.value = []
      skillCatalog.value = []
      instanceSkills.value = []
      return
    }
    remoteWorkspaces.value = await desktopApi.cloud.listRemoteWorkspaces()
    if (!selectedInstanceId.value) {
      selectedInstanceId.value = remoteWorkspaces.value[0]?.workspace.remoteInstanceId || ''
    }
    skillCatalog.value = await desktopApi.cloud.listSkills({ q: query.value || undefined })
    if (selectedInstanceId.value) {
      instanceSkills.value = await desktopApi.cloud.listInstanceSkills(selectedInstanceId.value)
    }
  } finally {
    loading.value = false
  }
}

async function refreshInstanceSkills() {
  if (!selectedInstanceId.value) {
    instanceSkills.value = []
    return
  }
  instanceSkills.value = await desktopApi.cloud.listInstanceSkills(selectedInstanceId.value)
}

async function install(skillId: string) {
  if (!selectedInstanceId.value) return
  await desktopApi.cloud.installSkill(selectedInstanceId.value, skillId)
  message.success('技能已安装')
  await refreshInstanceSkills()
}

async function toggle(skill: DesktopRemoteInstanceSkill) {
  if (!selectedInstanceId.value) return
  await desktopApi.cloud.updateInstanceSkill(selectedInstanceId.value, skill.skillId, {
    enabled: !skill.enabled,
  })
  message.success(skill.enabled ? '技能已禁用' : '技能已启用')
  await refreshInstanceSkills()
}

async function uninstall(skillId: string) {
  if (!selectedInstanceId.value) return
  await desktopApi.cloud.uninstallSkill(selectedInstanceId.value, skillId)
  message.success('技能已卸载')
  await refreshInstanceSkills()
}

watch(query, () => {
  load().catch(() => {})
})

watch(selectedInstanceId, () => {
  refreshInstanceSkills().catch(() => {})
})

onMounted(() => {
  load().catch(() => {})
})
</script>

<template>
  <div class="space-y-6">
    <div class="rounded-[2rem] border border-stone-200 bg-white p-6 shadow-sm">
      <div class="mb-4 flex items-center justify-between gap-3">
        <div>
          <div class="text-lg font-semibold">远程技能中心</div>
          <div class="text-sm text-stone-500">
            1.0 只接远程实例技能目录和实例安装状态，不接本地 MCP 市场。
          </div>
        </div>
        <NButton tertiary :loading="loading" @click="load">刷新</NButton>
      </div>
      <div class="grid gap-3 md:grid-cols-[220px_minmax(0,1fr)]">
        <NSelect
          v-model:value="selectedInstanceId"
          :options="instanceOptions"
          placeholder="选择远程实例"
        />
        <NInput v-model:value="query" placeholder="搜索技能名称、slug 或描述" />
      </div>
    </div>

    <NEmpty v-if="!cloudLoggedIn" description="先去设置页登录云端账号，再使用远程技能中心" />

    <template v-else>
      <div class="rounded-[2rem] border border-stone-200 bg-white p-6 shadow-sm">
        <div class="mb-4 text-sm font-medium uppercase tracking-[0.25em] text-stone-500">已安装技能</div>
        <NEmpty v-if="!instanceSkills.length" description="当前实例还没有安装技能" />
        <div v-else class="grid gap-4 xl:grid-cols-2">
          <NCard
            v-for="item in instanceSkills"
            :key="item.id"
            size="small"
            class="rounded-[1.5rem]"
          >
            <div class="flex items-start justify-between gap-3">
              <div>
                <div class="text-base font-semibold text-stone-800">{{ item.skill?.displayName || item.skillId }}</div>
                <div class="mt-1 text-sm text-stone-500">{{ item.skill?.description || '无描述' }}</div>
              </div>
              <NTag size="small" :type="item.enabled ? 'success' : 'default'">
                {{ item.enabled ? 'enabled' : 'disabled' }}
              </NTag>
            </div>
            <div class="mt-4 flex gap-2">
              <NButton size="small" tertiary @click="toggle(item)">
                {{ item.enabled ? '禁用' : '启用' }}
              </NButton>
              <NButton size="small" tertiary @click="uninstall(item.skillId)">卸载</NButton>
            </div>
          </NCard>
        </div>
      </div>

      <div class="rounded-[2rem] border border-stone-200 bg-white p-6 shadow-sm">
        <div class="mb-4 text-sm font-medium uppercase tracking-[0.25em] text-stone-500">技能目录</div>
        <NEmpty v-if="!skillCatalog.length" description="没有匹配的技能" />
        <div v-else class="grid gap-4 xl:grid-cols-2">
          <NCard
            v-for="skill in skillCatalog"
            :key="skill.id"
            size="small"
            class="rounded-[1.5rem]"
          >
            <div class="flex items-start justify-between gap-3">
              <div>
                <div class="text-base font-semibold text-stone-800">{{ skill.displayName }}</div>
                <div class="mt-1 text-sm text-stone-500">{{ skill.description || '无描述' }}</div>
              </div>
              <NTag size="small">{{ skill.version }}</NTag>
            </div>
            <div class="mt-3 flex flex-wrap gap-2">
              <NTag size="small">{{ skill.category }}</NTag>
              <NTag size="small">{{ skill.status }}</NTag>
              <NTag v-for="bin in skill.requiresBins.slice(0, 2)" :key="bin" size="small">
                bin: {{ bin }}
              </NTag>
              <NTag v-for="env in skill.requiresEnv.slice(0, 2)" :key="env" size="small">
                env: {{ env }}
              </NTag>
            </div>
            <div class="mt-4">
              <NButton
                type="primary"
                strong
                size="small"
                :disabled="!selectedInstanceId || installedSkillIds.has(skill.id)"
                @click="install(skill.id)"
              >
                {{ installedSkillIds.has(skill.id) ? '已安装' : '安装到实例' }}
              </NButton>
            </div>
          </NCard>
        </div>
      </div>
    </template>
  </div>
</template>
