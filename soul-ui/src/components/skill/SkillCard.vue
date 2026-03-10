<script setup lang="ts">
import { NCard, NTag, NButton } from 'naive-ui'
import type { SkillListItem } from '../../api/skills'

interface Props {
  skill: SkillListItem
  showActions?: boolean
}

defineProps<Props>()
const emit = defineEmits<{ click: []; install: [] }>()

const categoryLabel: Record<string, string> = {
  tool: '工具',
  strategy: '策略',
  integration: '集成',
  workflow: '工作流',
}

const statusColor: Record<string, 'success' | 'warning' | 'error' | 'default' | 'info'> = {
  approved: 'success',
  pending_review: 'warning',
  rejected: 'error',
  deprecated: 'default',
  draft: 'info',
}

const sourceLabel: Record<string, string> = {
  upload_bundle: '上传',
  builtin: '内置',
  git_import: 'Git',
  clawhub_import: 'ClawHub',
}

const visibilityLabel: Record<string, string> = {
  private: '私有',
  org: '组织',
  public: '公开',
}

const categoryEmoji: Record<string, string> = {
  tool: '🔧',
  strategy: '🧠',
  integration: '🔗',
  workflow: '⚙️',
}
</script>

<template>
  <NCard
    class="cursor-pointer transition hover:shadow-md"
    :bordered="true"
    size="small"
    @click="emit('click')"
  >
    <div class="flex items-start gap-3">
      <div class="text-3xl leading-none">{{ categoryEmoji[skill.category] ?? '📦' }}</div>
      <div class="min-w-0 flex-1">
        <div class="flex flex-wrap items-center gap-2">
          <span class="truncate font-semibold text-gray-800">{{ skill.display_name }}</span>
          <NTag :type="statusColor[skill.status] ?? 'default'" size="tiny">
            包 {{ skill.status }}
          </NTag>
          <NTag
            v-if="skill.latest_release_status"
            :type="statusColor[skill.latest_release_status] ?? 'default'"
            size="tiny"
            :bordered="false"
          >
            最新 Release {{ skill.latest_release_status }}
          </NTag>
          <NTag v-if="skill.is_builtin" type="info" size="tiny">内置</NTag>
        </div>

        <div class="mt-1 text-sm text-gray-500 line-clamp-2">
          {{ skill.description ?? '暂无描述' }}
        </div>

        <div class="mt-2 flex flex-wrap items-center gap-3 text-xs text-gray-400">
          <span>当前版本 v{{ skill.version }}</span>
          <span v-if="skill.latest_approved_version">已上架 v{{ skill.latest_approved_version }}</span>
          <span>{{ categoryLabel[skill.category] ?? skill.category }}</span>
          <span>{{ skill.install_count }} 次安装</span>
        </div>

        <div class="mt-2 flex flex-wrap gap-1">
          <NTag size="tiny" :bordered="false">
            {{ sourceLabel[skill.source_type] ?? skill.source_type }}
          </NTag>
          <NTag size="tiny" :bordered="false">
            {{ visibilityLabel[skill.visibility] ?? skill.visibility }}
          </NTag>
          <NTag v-for="tag in skill.tags.slice(0, 3)" :key="tag" size="tiny" :bordered="false">
            {{ tag }}
          </NTag>
        </div>

        <div
          v-if="skill.requires_bins.length > 0 || skill.requires_env.length > 0"
          class="mt-2 text-xs text-gray-400"
        >
          <span v-if="skill.requires_bins.length > 0">命令: {{ skill.requires_bins.join(', ') }}</span>
          <span v-if="skill.requires_env.length > 0" class="ml-2">环境变量: {{ skill.requires_env.join(', ') }}</span>
        </div>
      </div>
    </div>

    <div v-if="showActions" class="mt-3 flex justify-end">
      <NButton type="primary" size="small" @click.stop="emit('install')">
        安装
      </NButton>
    </div>
  </NCard>
</template>
