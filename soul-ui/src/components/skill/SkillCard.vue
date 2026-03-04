<script setup lang="ts">
import { computed } from 'vue'
import { NCard, NTag, NButton, NSpace } from 'naive-ui'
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
      <div class="flex-1 min-w-0">
        <div class="flex items-center gap-2 flex-wrap">
          <span class="font-semibold text-gray-800 truncate">{{ skill.display_name }}</span>
          <NTag :type="statusColor[skill.status] ?? 'default'" size="tiny">
            {{ skill.status }}
          </NTag>
          <NTag v-if="skill.is_builtin" type="info" size="tiny">内置</NTag>
        </div>
        <div class="mt-1 text-sm text-gray-500 line-clamp-2">
          {{ skill.description ?? '暂无描述' }}
        </div>
        <div class="mt-2 flex items-center gap-3 text-xs text-gray-400">
          <span>v{{ skill.version }}</span>
          <span>{{ categoryLabel[skill.category] ?? skill.category }}</span>
          <span>{{ skill.install_count }} 次安装</span>
        </div>
        <div v-if="skill.tags.length > 0" class="mt-1.5 flex flex-wrap gap-1">
          <NTag v-for="tag in skill.tags.slice(0, 3)" :key="tag" size="tiny" :bordered="false">
            {{ tag }}
          </NTag>
        </div>
        <div v-if="skill.requires_bins.length > 0 || skill.requires_env.length > 0" class="mt-1.5 text-xs text-gray-400">
          <span v-if="skill.requires_bins.length > 0">需要: {{ skill.requires_bins.join(', ') }}</span>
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
