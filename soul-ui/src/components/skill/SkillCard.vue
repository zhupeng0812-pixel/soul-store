<script setup lang="ts">
import { NCard, NTag, NButton } from 'naive-ui'
import type { SkillListItem } from '../../api/skills'

interface Props {
  skill: SkillListItem
  showActions?: boolean
}

const props = defineProps<Props>()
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
    :class="[
      props.showActions ? 'h-[300px]' : 'h-[264px]',
      'cursor-pointer transition hover:shadow-md',
    ]"
    :bordered="true"
    size="small"
    @click="emit('click')"
  >
    <div class="flex h-full flex-col">
      <div class="flex items-start gap-3">
        <div class="shrink-0 pt-0.5 text-3xl leading-none">{{ categoryEmoji[skill.category] ?? '📦' }}</div>
        <div class="flex min-w-0 flex-1 flex-col">
          <div class="flex items-center gap-2">
            <span class="truncate font-semibold text-gray-800" :title="skill.display_name">{{ skill.display_name }}</span>
          </div>

          <div class="mt-2 flex h-6 flex-wrap items-center gap-1 overflow-hidden">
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

          <div
            class="mt-2 h-12 overflow-hidden text-sm leading-6 text-gray-500 line-clamp-2"
            :title="skill.description ?? '暂无描述'"
          >
            {{ skill.description ?? '暂无描述' }}
          </div>

          <div class="mt-2 grid h-9 grid-cols-2 gap-x-3 gap-y-1 overflow-hidden text-xs text-gray-400">
            <span>当前版本 v{{ skill.version }}</span>
            <span v-if="skill.latest_approved_version">已上架 v{{ skill.latest_approved_version }}</span>
            <span>{{ categoryLabel[skill.category] ?? skill.category }}</span>
            <span>{{ skill.install_count }} 次安装</span>
          </div>

          <div class="mt-2 flex h-6 flex-wrap gap-1 overflow-hidden">
            <NTag size="tiny" :bordered="false">
              {{ sourceLabel[skill.source_type] ?? skill.source_type }}
            </NTag>
            <NTag size="tiny" :bordered="false">
              {{ visibilityLabel[skill.visibility] ?? skill.visibility }}
            </NTag>
            <NTag v-for="tag in skill.tags.slice(0, 3)" :key="tag" size="tiny" :bordered="false">
              <span class="inline-block max-w-[120px] truncate" :title="tag">{{ tag }}</span>
            </NTag>
          </div>

          <div
            class="mt-2 h-8 overflow-hidden text-xs leading-4 text-gray-400"
            :title="[
              skill.requires_bins.length > 0 ? `命令: ${skill.requires_bins.join(', ')}` : '',
              skill.requires_env.length > 0 ? `环境变量: ${skill.requires_env.join(', ')}` : '',
            ].filter(Boolean).join(' | ')"
          >
            <div
              v-if="skill.requires_bins.length > 0 || skill.requires_env.length > 0"
              class="line-clamp-2"
            >
              <span v-if="skill.requires_bins.length > 0">命令: {{ skill.requires_bins.join(', ') }}</span>
              <span v-if="skill.requires_env.length > 0" class="ml-2">环境变量: {{ skill.requires_env.join(', ') }}</span>
            </div>
          </div>
        </div>
      </div>

      <div v-if="showActions" class="mt-auto flex justify-end pt-3">
        <NButton type="primary" size="small" @click.stop="emit('install')">
          安装
        </NButton>
      </div>
    </div>
  </NCard>
</template>
