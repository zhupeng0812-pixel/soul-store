<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NTag } from 'naive-ui'
import type { DesktopRemoteRuntimeSkillPlatformInstall } from '../types'

interface SkillsCenterRowItem {
  key: string
  slug: string
  displayName: string
  description?: string | null
  tags?: string[]
  latestVersion?: string | null
  updatedAt?: string | null
  installed?: boolean
  pathCount?: number
  primaryPath?: string | null
  missingEnv?: string[]
  missingBins?: string[]
  osBlocked?: boolean
  canInstall?: boolean
  canUninstall?: boolean
  platformInstall?: DesktopRemoteRuntimeSkillPlatformInstall | null
}

const props = defineProps<{
  item: SkillsCenterRowItem
  view: 'installed' | 'store'
  installing?: boolean
  uninstalling?: boolean
}>()

const emit = defineEmits<{
  details: []
  install: []
  uninstall: []
}>()

const subtitle = computed(() => {
  const parts = [props.item.slug]
  if (props.item.latestVersion) {
    parts.push(`v${props.item.latestVersion}`)
  }
  if (props.item.updatedAt) {
    const date = new Date(props.item.updatedAt)
    if (!Number.isNaN(date.getTime())) {
      parts.push(date.toLocaleString('zh-CN', {
        month: '2-digit',
        day: '2-digit',
        hour: '2-digit',
        minute: '2-digit',
      }))
    }
  }
  return parts.join('  ·  ')
})

const dependencyWarning = computed(() => {
  if (props.item.osBlocked) return '系统不兼容'
  const missingCount =
    (Array.isArray(props.item.missingEnv) ? props.item.missingEnv.length : 0)
    + (Array.isArray(props.item.missingBins) ? props.item.missingBins.length : 0)
  return missingCount > 0 ? `缺少 ${missingCount} 项依赖` : ''
})
</script>

<template>
  <article class="skills-list-row">
    <div class="skills-list-row-main">
      <div class="skills-list-row-head">
        <button type="button" class="skills-list-row-title" @click="emit('details')">
          {{ item.displayName }}
        </button>
        <NTag v-if="item.installed" size="small" type="success" :bordered="false">
          已安装
        </NTag>
        <NTag v-if="item.platformInstall" size="small" :bordered="false">
          平台托管
        </NTag>
        <NTag v-if="dependencyWarning" size="small" type="warning" :bordered="false">
          {{ dependencyWarning }}
        </NTag>
        <NTag
          v-if="view === 'installed' && (item.pathCount || 0) > 1"
          size="small"
          :bordered="false"
        >
          {{ item.pathCount }} 路径
        </NTag>
      </div>
      <div class="skills-list-row-subtitle">{{ subtitle }}</div>
      <div v-if="item.description" class="skills-list-row-description">
        {{ item.description }}
      </div>
      <div v-if="item.tags?.length" class="skills-list-row-tags">
        <span v-for="tag in item.tags" :key="tag" class="skills-list-row-tag">{{ tag }}</span>
      </div>
      <div v-if="view === 'installed' && item.primaryPath" class="skills-list-row-path">
        {{ item.primaryPath }}
      </div>
    </div>

    <div class="skills-list-row-actions">
      <NButton size="small" tertiary @click="emit('details')">详情</NButton>
      <NButton
        v-if="view === 'store' && item.canInstall && !item.installed"
        size="small"
        type="primary"
        strong
        :loading="installing"
        @click="emit('install')"
      >
        安装
      </NButton>
      <NButton
        v-if="item.canUninstall && item.installed"
        size="small"
        tertiary
        type="error"
        :loading="uninstalling"
        @click="emit('uninstall')"
      >
        移除
      </NButton>
    </div>
  </article>
</template>

<style scoped>
.skills-list-row {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 12px;
  padding: 10px 12px;
  border-bottom: 1px solid var(--desktop-border);
}

.skills-list-row-main {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 4px;
}

.skills-list-row-head {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.skills-list-row-title {
  min-width: 0;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--desktop-text);
  font-size: 13px;
  font-weight: 600;
  line-height: 1.5;
  cursor: pointer;
}

.skills-list-row-title:hover {
  color: var(--desktop-brand-strong);
}

.skills-list-row-subtitle {
  overflow: hidden;
  color: var(--desktop-soft);
  font-size: 11px;
  line-height: 1.5;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.skills-list-row-description {
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.55;
  display: -webkit-box;
  overflow: hidden;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.skills-list-row-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}

.skills-list-row-tag {
  color: var(--desktop-soft);
  font-size: 11px;
  line-height: 1.4;
}

.skills-list-row-path {
  overflow: hidden;
  color: var(--desktop-soft);
  font-size: 11px;
  line-height: 1.5;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.skills-list-row-actions {
  display: flex;
  align-items: flex-start;
  gap: 6px;
}

@media (max-width: 900px) {
  .skills-list-row {
    grid-template-columns: minmax(0, 1fr);
  }

  .skills-list-row-actions {
    justify-content: flex-start;
  }
}
</style>
