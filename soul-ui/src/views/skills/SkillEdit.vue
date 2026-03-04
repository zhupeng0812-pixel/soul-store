<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  NButton,
  NCard,
  NForm,
  NFormItem,
  NInput,
  NSelect,
  NDynamicTags,
  NSpace,
  NSpin,
  useMessage,
} from 'naive-ui'
import {
  getSkill,
  createSkill,
  updateSkill,
  type SkillCreate,
} from '../../api/skills'
import BreadcrumbNav from '../../components/layout/BreadcrumbNav.vue'

const route = useRoute()
const router = useRouter()
const message = useMessage()

const skillId = route.params.id as string | undefined
const isNew = computed(() => !skillId || skillId === 'new')

const loading = ref(false)
const saving = ref(false)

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
})

const breadcrumbItems = computed(() => [
  { label: '总览', path: '/' },
  { label: '技能库', path: '/skills' },
  { label: isNew.value ? '上传技能' : '编辑技能' },
])

const categoryOptions = [
  { label: '🔧 工具', value: 'tool' },
  { label: '🧠 策略', value: 'strategy' },
  { label: '🔗 集成', value: 'integration' },
  { label: '⚙️ 工作流', value: 'workflow' },
]

const fileInputRef = ref<HTMLInputElement | null>(null)

function triggerFileInput() {
  fileInputRef.value?.click()
}

async function handleFileChange(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file) return
  const text = await file.text()
  form.value.skill_content = text
  // 尝试从 frontmatter 自动填充
  parseFrontmatter(text)
  ;(e.target as HTMLInputElement).value = ''
}

function parseFrontmatter(content: string) {
  try {
    const match = content.match(/^---\s*\n([\s\S]*?)\n---\s*\n/)
    if (!match || !match[1]) return
    // 简单解析 key: value
    const lines = match[1].split('\n')
    const meta: Record<string, unknown> = {}
    for (const line of lines) {
      const [k, ...rest] = line.split(':')
      if (k !== undefined && rest.length) {
        meta[k.trim()] = rest.join(':').trim()
      }
    }
    if (meta.name) form.value.display_name = form.value.display_name || (meta.name as string)
    if (meta.description) form.value.description = meta.description as string
    if (meta.version) form.value.version = meta.version as string
  } catch {
    // 忽略解析错误
  }
}

async function load() {
  if (isNew.value) return
  loading.value = true
  try {
    const skill = await getSkill(skillId!)
    form.value = {
      display_name: skill.display_name,
      skill_content: skill.skill_content,
      category: skill.category,
      tags: skill.tags,
      description: skill.description ?? '',
      version: skill.version,
      requires_bins: skill.requires_bins,
      requires_env: skill.requires_env,
      requires_os: skill.requires_os,
    }
  } catch {
    message.error('加载技能失败')
  } finally {
    loading.value = false
  }
}

async function handleSave(submitAfter = false) {
  if (!form.value.display_name.trim() || !form.value.skill_content.trim()) {
    message.warning('请填写技能名称和内容')
    return
  }
  saving.value = true
  try {
    if (isNew.value) {
      const created = await createSkill(form.value as SkillCreate)
      message.success('已创建')
      if (submitAfter) {
        await router.push(`/skills/${created.id}`)
      } else {
        router.push(`/skills/${created.id}`)
      }
    } else {
      await updateSkill(skillId!, form.value)
      message.success('已保存')
      router.push(`/skills/${skillId}`)
    }
  } catch (e: unknown) {
    const err = e as { response?: { data?: { detail?: string } } }
    message.error(err.response?.data?.detail ?? '保存失败')
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="flex flex-col gap-4">
    <BreadcrumbNav :items="breadcrumbItems" />

    <NSpin :show="loading">
      <div class="grid gap-4 lg:grid-cols-2">
        <!-- 编辑区 -->
        <NCard :title="isNew ? '上传技能' : '编辑技能'" size="small">
          <input ref="fileInputRef" type="file" accept=".md,text/markdown" class="hidden" @change="handleFileChange" />
          <NButton size="small" class="mb-4" @click="triggerFileInput">
            📁 上传 SKILL.md 文件（自动解析）
          </NButton>

          <NForm label-placement="top" :model="form">
            <NFormItem label="展示名称 *">
              <NInput v-model:value="form.display_name" placeholder="e.g. 网页搜索助手" />
            </NFormItem>
            <NFormItem label="分类">
              <NSelect v-model:value="form.category" :options="categoryOptions" />
            </NFormItem>
            <NFormItem label="版本">
              <NInput v-model:value="form.version" placeholder="0.1.0" />
            </NFormItem>
            <NFormItem label="描述">
              <NInput v-model:value="form.description" type="textarea" :rows="2" placeholder="简要描述技能用途" />
            </NFormItem>
            <NFormItem label="标签">
              <NDynamicTags v-model:value="form.tags" />
            </NFormItem>
            <NFormItem label="SKILL.md 内容 *">
              <NInput
                v-model:value="form.skill_content"
                type="textarea"
                :rows="12"
                placeholder="粘贴 SKILL.md 内容，或通过上方按钮上传文件"
                style="font-family: monospace; font-size: 13px"
              />
            </NFormItem>
          </NForm>

          <NSpace class="mt-4">
            <NButton :loading="saving" @click="handleSave(false)">保存草稿</NButton>
            <NButton type="primary" :loading="saving" @click="handleSave(true)">保存并查看</NButton>
            <NButton @click="router.back()">取消</NButton>
          </NSpace>
        </NCard>

        <!-- 依赖配置 -->
        <NCard size="small" title="依赖配置（可选，会从 frontmatter 自动解析）">
          <NForm label-placement="top">
            <NFormItem label="需要的命令行工具（requires_bins）">
              <NDynamicTags v-model:value="form.requires_bins" />
            </NFormItem>
            <NFormItem label="需要的环境变量（requires_env）">
              <NDynamicTags v-model:value="form.requires_env" />
            </NFormItem>
            <NFormItem label="支持的操作系统（requires_os，空=全平台）">
              <NDynamicTags v-model:value="form.requires_os" />
            </NFormItem>
          </NForm>
        </NCard>
      </div>
    </NSpin>
  </div>
</template>
