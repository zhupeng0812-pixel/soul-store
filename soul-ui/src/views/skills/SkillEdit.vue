<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NAlert,
  NButton,
  NCard,
  NDynamicTags,
  NForm,
  NFormItem,
  NInput,
  NRadioButton,
  NRadioGroup,
  NSelect,
  NSpace,
  NSpin,
  useMessage,
} from 'naive-ui'
import {
  createSkill,
  createSkillRelease,
  getSkill,
  listSkillReleases,
  replaceSkillDraftBundle,
  updateSkill,
  uploadSkillBundle,
  uploadSkillReleaseBundle,
  type SkillCreate,
  type SkillReleaseResponse,
} from '../../api/skills'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()

const skillId = route.params.id as string | undefined
const isNew = computed(() => !skillId || skillId === 'new')

const loading = ref(false)
const saving = ref(false)
const editorMode = ref<'bundle' | 'manual'>('bundle')
const skillName = ref('')
const selectedRelease = ref<SkillReleaseResponse | null>(null)
const skillStatus = ref<string | null>(null)
const latestApprovedVersion = ref<string | null>(null)
const bundleFile = ref<File | null>(null)

const form = ref({
  display_name: '',
  skill_content: '',
  category: 'tool',
  tags: [] as string[],
  description: '',
  version: '0.1.0',
  requires_bins: [] as string[],
  requires_env: [] as string[],
  requires_os: [] as string[],
  visibility: 'private',
})

const canEditExistingDraft = computed(() => {
  if (!selectedRelease.value) return false
  return ['draft', 'rejected'].includes(selectedRelease.value.release_status)
})

const isBundleMode = computed(() => editorMode.value === 'bundle')
const bundleInputRef = ref<HTMLInputElement | null>(null)
const fileInputRef = ref<HTMLInputElement | null>(null)

const pageTitle = computed(() => {
  if (isNew.value) return '创建技能包'
  if (canEditExistingDraft.value) return `编辑 Draft Release${selectedRelease.value ? ` v${selectedRelease.value.version}` : ''}`
  return '创建新 Release'
})

const submitLabel = computed(() => {
  if (isBundleMode.value) {
    if (isNew.value) return '上传并创建技能包'
    return canEditExistingDraft.value ? '上传并替换 Draft Release' : '上传并创建 Draft Release'
  }
  if (isNew.value) return '创建技能包'
  return canEditExistingDraft.value ? '保存 Draft Release' : '创建 Draft Release'
})

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: '技能库', path: '/skills' },
  { label: isNew.value ? '创建技能包' : pageTitle.value },
])

const categoryOptions = [
  { label: '工具', value: 'tool' },
  { label: '策略', value: 'strategy' },
  { label: '集成', value: 'integration' },
  { label: '工作流', value: 'workflow' },
]

const visibilityOptions = [
  { label: '私有', value: 'private' },
  { label: '组织共享', value: 'org' },
  { label: '公开', value: 'public' },
]

function triggerFileInput() {
  fileInputRef.value?.click()
}

function triggerBundleInput() {
  bundleInputRef.value?.click()
}

async function handleFileChange(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  const text = await file.text()
  form.value.skill_content = text
  parseFrontmatter(text)
  ;(event.target as HTMLInputElement).value = ''
}

function handleBundleChange(event: Event) {
  const file = (event.target as HTMLInputElement).files?.[0]
  if (!file) return
  bundleFile.value = file
  ;(event.target as HTMLInputElement).value = ''
}

function clearBundleFile() {
  bundleFile.value = null
}

function parseFrontmatter(content: string) {
  const match = content.match(/^---\s*\n([\s\S]*?)\n---\s*\n/)
  if (!match?.[1]) return

  const lines = match[1].split('\n')
  const meta: Record<string, string> = {}
  for (const line of lines) {
    const [key, ...rest] = line.split(':')
    if (key && rest.length) meta[key.trim()] = rest.join(':').trim()
  }

  if (meta.name && !form.value.display_name) form.value.display_name = meta.name
  if (meta.description) form.value.description = meta.description
  if (meta.version) form.value.version = meta.version
}

async function load() {
  if (isNew.value) return
  loading.value = true
  try {
    const [skill, releases] = await Promise.all([
      getSkill(skillId!),
      listSkillReleases(skillId!),
    ])

    skillName.value = skill.display_name
    skillStatus.value = skill.status
    latestApprovedVersion.value = skill.latest_approved_release?.version ?? null
    selectedRelease.value = releases.find(release => release.id === skill.latest_release_id) ?? releases[0] ?? null
    editorMode.value = canEditExistingDraft.value ? 'manual' : 'bundle'

    form.value = {
      display_name: skill.display_name,
      skill_content: selectedRelease.value?.skill_content_snapshot ?? skill.skill_content,
      category: skill.category,
      tags: skill.tags,
      description: skill.description ?? '',
      version: selectedRelease.value?.version ?? skill.version,
      requires_bins: skill.requires_bins,
      requires_env: skill.requires_env,
      requires_os: skill.requires_os,
      visibility: skill.visibility,
    }
  } catch {
    message.error('加载技能失败')
  } finally {
    loading.value = false
  }
}

async function saveWithBundle() {
  if (!bundleFile.value) {
    message.warning('请先上传技能包压缩包')
    return
  }

  if (isNew.value) {
    const created = await uploadSkillBundle({
      bundle: bundleFile.value,
      display_name: form.value.display_name || null,
      category: form.value.category,
      tags: form.value.tags,
      slug: null,
      description: form.value.description || null,
      visibility: form.value.visibility,
      source_type: 'upload_bundle',
      requires_env: form.value.requires_env,
      requires_bins: form.value.requires_bins,
      requires_os: form.value.requires_os,
    })
    message.success('技能包已创建')
    await router.push(`/skills/${created.id}`)
    return
  }

  if (canEditExistingDraft.value) {
    const updated = await replaceSkillDraftBundle(skillId!, {
      bundle: bundleFile.value,
      display_name: form.value.display_name || null,
      category: form.value.category,
      tags: form.value.tags,
      description: form.value.description || null,
      visibility: form.value.visibility,
      requires_env: form.value.requires_env,
      requires_bins: form.value.requires_bins,
      requires_os: form.value.requires_os,
    })
    message.success('Draft Release 已更新')
    await router.push(`/skills/${updated.id}?release=${updated.latest_release_id ?? ''}`)
    return
  }

  const release = await uploadSkillReleaseBundle(skillId!, {
    bundle: bundleFile.value,
    version: form.value.version || null,
    description: form.value.description || null,
    requires_env: form.value.requires_env,
    requires_bins: form.value.requires_bins,
    requires_os: form.value.requires_os,
  })
  message.success('新 Draft Release 已创建')
  await router.push(`/skills/${skillId}?release=${release.id}`)
}

async function saveManually() {
  if (!form.value.display_name.trim() || !form.value.skill_content.trim()) {
    message.warning('请填写技能名称和 SKILL.md 内容')
    return
  }

  if (isNew.value) {
    const created = await createSkill(form.value as SkillCreate)
    message.success('技能包已创建')
    await router.push(`/skills/${created.id}`)
    return
  }

  if (canEditExistingDraft.value) {
    const updated = await updateSkill(skillId!, form.value)
    message.success('Draft Release 已更新')
    await router.push(`/skills/${updated.id}?release=${updated.latest_release_id ?? ''}`)
    return
  }

  const release = await createSkillRelease(skillId!, {
    skill_content: form.value.skill_content,
    description: form.value.description || undefined,
    version: form.value.version || undefined,
    requires_bins: form.value.requires_bins,
    requires_env: form.value.requires_env,
    requires_os: form.value.requires_os,
    extra_files: {},
  })
  message.success('新 Draft Release 已创建')
  await router.push(`/skills/${skillId}?release=${release.id}`)
}

async function handleSave() {
  saving.value = true
  try {
    if (isBundleMode.value) {
      await saveWithBundle()
      return
    }
    await saveManually()
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string | Record<string, unknown> } } }
    const detail = err.response?.data?.detail
    message.error(typeof detail === 'string' ? detail : '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="flex flex-col gap-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NSpin :show="loading">
      <div class="grid gap-4 lg:grid-cols-[1.2fr_0.8fr]">
        <div class="flex flex-col gap-4">
          <NAlert type="info" :show-icon="false">
            <template #header>{{ pageTitle }}</template>
            <div v-if="isBundleMode">
              当前保存方式是上传完整技能包压缩文件，后端会解析 `SKILL.md`、整理 `files/*`，并生成 artifact 存储到配置好的后端存储。
            </div>
            <div v-else-if="isNew">
              首次创建会生成一个 `draft` Release。
            </div>
            <div v-else-if="canEditExistingDraft">
              当前正在编辑最新的 `{{ selectedRelease?.release_status }}` Release。
            </div>
            <div v-else>
              当前技能包已有已审核版本，本次保存会新建一个 Draft Release，不会覆盖已上架版本。
            </div>
          </NAlert>

          <NCard size="small">
            <NForm label-placement="top">
              <NFormItem label="提交方式">
                <NRadioGroup v-model:value="editorMode" name="editor-mode">
                  <NSpace>
                    <NRadioButton value="bundle">上传技能包</NRadioButton>
                    <NRadioButton value="manual">手动编辑</NRadioButton>
                  </NSpace>
                </NRadioGroup>
              </NFormItem>
            </NForm>

            <input
              ref="bundleInputRef"
              type="file"
              accept=".zip,.tar,.tar.gz,.tgz,application/zip,application/x-tar,application/gzip"
              class="hidden"
              @change="handleBundleChange"
            />
            <input ref="fileInputRef" type="file" accept=".md,text/markdown" class="hidden" @change="handleFileChange" />

            <NAlert v-if="isBundleMode" type="default" class="mb-4">
              <div class="flex flex-col gap-3">
                <div>推荐上传目录压缩包，目录中至少包含 `SKILL.md`，其余文件会被规范化到 `files/` 后再入库。</div>
                <NSpace>
                  <NButton size="small" @click="triggerBundleInput">选择 bundle 文件</NButton>
                  <NButton v-if="bundleFile" size="small" secondary @click="clearBundleFile">清除</NButton>
                </NSpace>
                <div v-if="bundleFile" class="text-sm text-gray-600">
                  已选择：{{ bundleFile.name }}（{{ Math.ceil(bundleFile.size / 1024) }} KB）
                </div>
              </div>
            </NAlert>

            <NButton v-else size="small" class="mb-4" @click="triggerFileInput">
              上传 SKILL.md
            </NButton>

            <NForm label-placement="top" :model="form">
              <NFormItem :label="isBundleMode ? '展示名称（可选覆盖）' : '展示名称 *'">
                <NInput
                  v-model:value="form.display_name"
                  placeholder="例如：网页搜索助手"
                  :disabled="!isNew && !canEditExistingDraft"
                />
              </NFormItem>
              <div class="grid gap-4 md:grid-cols-2">
                <NFormItem label="分类">
                  <NSelect v-model:value="form.category" :options="categoryOptions" :disabled="!isNew && !canEditExistingDraft" />
                </NFormItem>
                <NFormItem label="可见性">
                  <NSelect
                    v-model:value="form.visibility"
                    :options="visibilityOptions"
                    :disabled="!isNew && !canEditExistingDraft"
                  />
                </NFormItem>
              </div>
              <NFormItem :label="isBundleMode ? 'Release 版本（可选覆盖）' : 'Release 版本'">
                <NInput v-model:value="form.version" placeholder="1.0.0" />
              </NFormItem>
              <NFormItem label="描述">
                <NInput v-model:value="form.description" type="textarea" :rows="3" placeholder="简要描述技能用途" />
              </NFormItem>
              <NFormItem label="标签">
                <NDynamicTags v-model:value="form.tags" :disabled="!isNew && !canEditExistingDraft" />
              </NFormItem>
              <NFormItem v-if="!isBundleMode" label="SKILL.md 内容 *">
                <NInput
                  v-model:value="form.skill_content"
                  type="textarea"
                  :rows="16"
                  placeholder="粘贴或上传 SKILL.md 内容"
                  style="font-family: monospace; font-size: 13px"
                />
              </NFormItem>
            </NForm>

            <NSpace class="mt-4">
              <NButton :loading="saving" @click="handleSave">{{ submitLabel }}</NButton>
              <NButton @click="router.back()">取消</NButton>
            </NSpace>
          </NCard>
        </div>

        <div class="flex flex-col gap-4">
          <NCard size="small" title="依赖配置">
            <NForm label-placement="top">
              <NFormItem label="requires_bins">
                <NDynamicTags v-model:value="form.requires_bins" />
              </NFormItem>
              <NFormItem label="requires_env">
                <NDynamicTags v-model:value="form.requires_env" />
              </NFormItem>
              <NFormItem label="requires_os">
                <NDynamicTags v-model:value="form.requires_os" />
              </NFormItem>
            </NForm>
          </NCard>

          <NCard v-if="!isNew" size="small" title="当前上下文">
            <div class="space-y-2 text-sm text-gray-600">
              <div>技能包：{{ skillName }}</div>
              <div v-if="skillStatus">包状态：{{ skillStatus }}</div>
              <div v-if="selectedRelease">当前基准 Release：v{{ selectedRelease.version }}</div>
              <div v-if="latestApprovedVersion">已上架版本：v{{ latestApprovedVersion }}</div>
            </div>
          </NCard>
        </div>
      </div>
    </NSpin>
  </div>
</template>
