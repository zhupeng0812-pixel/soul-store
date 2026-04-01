<script setup lang="ts">
import { computed } from 'vue'
import { NButton, NDrawer, NDrawerContent, NEmpty, NInput, NSpin, NTag } from 'naive-ui'
import type {
  DesktopSkillCredentialField,
  DesktopOpenClawSecretEnvItem,
  DesktopRemoteRuntimeSkillPlatformInstall,
  DesktopSkillHomeSkillDetail,
} from '../types'

interface SkillDetailItem {
  slug: string
  displayName: string
  description?: string | null
  namespace?: string
  name?: string
  installed?: boolean
  latestVersion?: string | null
  updatedAt?: string | null
  author?: string | null
  homepage?: string | null
  tags?: string[]
  paths?: string[]
  canInstall?: boolean
  canUninstall?: boolean
  requiresEnv?: string[]
  requiresBins?: string[]
  missingEnv?: string[]
  missingBins?: string[]
  osBlocked?: boolean
  platformInstall?: DesktopRemoteRuntimeSkillPlatformInstall | null
}

const props = defineProps<{
  visible: boolean
  item: SkillDetailItem | null
  detail: DesktopSkillHomeSkillDetail | null
  loading?: boolean
  installing?: boolean
  uninstalling?: boolean
  credentialFields?: DesktopSkillCredentialField[]
  envItems?: DesktopOpenClawSecretEnvItem[]
  envSavingKey?: string | null
  envDrafts?: Record<string, string>
}>()

const emit = defineEmits<{
  close: []
  install: []
  uninstall: []
  saveEnv: [payload: { key: string; value: string }]
  clearEnv: [key: string]
  updateEnvDraft: [payload: { key: string; value: string }]
}>()

const resolvedDescription = computed(() => props.detail?.description || props.item?.description || '')
const resolvedAuthor = computed(() => props.detail?.author || props.item?.author || '')
const resolvedHomepage = computed(() => props.detail?.homepage || props.item?.homepage || '')
const resolvedTags = computed(() => props.detail?.tags || props.item?.tags || [])
const envStateMap = computed(() => {
  const entries = Array.isArray(props.envItems) ? props.envItems : []
  return new Map(entries.map((item) => [item.key, item]))
})
const envRows = computed(() =>
  (Array.isArray(props.credentialFields) ? props.credentialFields : []).map((field) => {
    const state = envStateMap.value.get(field.env)
    return {
      key: field.env,
      label: field.label,
      description: field.description,
      input: field.input,
      helpUrl: field.helpUrl,
      hasValue: Boolean(state?.hasValue),
      masked: state?.masked || '',
    }
  }),
)

function formatDateTime(value: string | null | undefined) {
  if (!value) return '未记录'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN')
}

function saveEnv(key: string) {
  const value = String(props.envDrafts?.[key] || '').trim()
  if (!value) return
  emit('saveEnv', { key, value })
}

function clearEnv(key: string) {
  emit('clearEnv', key)
}

function updateEnvDraft(key: string, value: string) {
  emit('updateEnvDraft', { key, value })
}
</script>

<template>
  <NDrawer
    :show="visible"
    placement="right"
    :width="460"
    resizable
    @update:show="(value) => { if (!value) emit('close') }"
  >
    <NDrawerContent closable body-content-style="padding: 0;">
      <template #header>
        <div class="skill-detail-header">
          <div class="skill-detail-title">{{ item?.displayName || '技能详情' }}</div>
          <div class="skill-detail-subtitle">{{ item?.slug || '' }}</div>
        </div>
      </template>

      <NSpin :show="Boolean(loading)">
        <div v-if="item" class="skill-detail-shell">
          <section class="skill-detail-section">
            <div class="skill-detail-actions">
              <NTag v-if="item.installed" size="small" type="success" :bordered="false">
                已安装
              </NTag>
              <NTag
                v-if="item.platformInstall"
                size="small"
                :bordered="false"
              >
                平台托管
              </NTag>
              <NButton
                v-if="item.canInstall && !item.installed"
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
            <div v-if="resolvedDescription" class="skill-detail-description">
              {{ resolvedDescription }}
            </div>
            <div class="skill-detail-grid">
              <div class="skill-detail-field">
                <div class="skill-detail-label">最新版本</div>
                <div class="skill-detail-value">{{ item.latestVersion || '未标注' }}</div>
              </div>
              <div class="skill-detail-field">
                <div class="skill-detail-label">更新时间</div>
                <div class="skill-detail-value">{{ formatDateTime(item.updatedAt) }}</div>
              </div>
              <div class="skill-detail-field">
                <div class="skill-detail-label">作者</div>
                <div class="skill-detail-value">{{ resolvedAuthor || '未标注' }}</div>
              </div>
              <div class="skill-detail-field">
                <div class="skill-detail-label">安装来源</div>
                <div class="skill-detail-value">
                  {{ item.platformInstall ? '平台托管' : '运行时工作区' }}
                </div>
              </div>
              <div class="skill-detail-field">
                <div class="skill-detail-label">主页</div>
                <div class="skill-detail-value skill-detail-link">
                  {{ resolvedHomepage || '未提供' }}
                </div>
              </div>
            </div>
            <div v-if="resolvedTags.length" class="skill-detail-tags">
              <span v-for="tag in resolvedTags" :key="tag" class="skill-detail-tag">
                {{ tag }}
              </span>
            </div>
          </section>

          <section
            v-if="item.paths?.length"
            class="skill-detail-section"
          >
            <div class="skill-detail-section-title">运行时路径</div>
            <div v-for="path in item.paths" :key="path" class="skill-detail-path">
              {{ path }}
            </div>
          </section>

          <section
            v-if="item.requiresBins?.length || item.requiresEnv?.length || item.osBlocked"
            class="skill-detail-section"
          >
            <div class="skill-detail-section-title">依赖与兼容性</div>
            <div v-if="item.requiresBins?.length" class="skill-detail-list">
              <span class="skill-detail-list-label">二进制</span>
              <span
                v-for="key in item.requiresBins"
                :key="key"
                class="skill-detail-pill"
                :class="{ 'skill-detail-pill-warning': item.missingBins?.includes(key) }"
              >
                {{ key }}
              </span>
            </div>
            <div v-if="item.osBlocked" class="skill-detail-warning">
              当前实例系统与该技能要求不兼容。
            </div>
          </section>

          <section v-if="envRows.length" class="skill-detail-section">
            <div class="skill-detail-section-title">环境变量</div>
            <div v-for="env in envRows" :key="env.key" class="skill-env-row">
              <div class="skill-env-meta">
                <div class="skill-env-key"><span>{{ env.label }}</span>
                 
                <div class="skill-env-state">
                  {{ env.hasValue ? (env.masked || '已配置') : '未配置' }}
                    <a
                    style="margin-left: 10px;"
                  v-if="env.helpUrl"
                  class="skill-env-link"
                  :href="env.helpUrl"
                  target="_blank"
                  rel="noreferrer"
                >
                  获取方式
                </a>
                </div>
              
              </div>
               
              </div>
              <div class="skill-env-actions">
                <NInput
                  :value="props.envDrafts?.[env.key] || ''"
                  size="small"
                  :type="env.input === 'password' ? 'password' : 'text'"
                  show-password-on="mousedown"
                  placeholder="填写新的值"
                  @update:value="(value) => updateEnvDraft(env.key, String(value || ''))"
                />
                <NButton
                  size="small"
                  tertiary
                  :loading="envSavingKey === env.key"
                  @click="saveEnv(env.key)"
                >
                  保存
                </NButton>
                <NButton
                  size="small"
                  tertiary
                  type="error"
                  :disabled="!env.hasValue"
                  :loading="envSavingKey === env.key"
                  @click="clearEnv(env.key)"
                >
                  清空
                </NButton>
                <div v-if="env.description" class="skill-env-description">{{ env.description }}</div>
              </div>
            </div>
          </section>

          <section v-if="detail?.versions?.length" class="skill-detail-section">
            <div class="skill-detail-section-title">版本</div>
            <div
              v-for="version in detail.versions"
              :key="version.id || version.version || 'version'"
              class="skill-detail-version-row"
            >
              <span>{{ version.version || '未命名版本' }}</span>
              <span>{{ formatDateTime(version.publishedAt) }}</span>
            </div>
          </section>
        </div>
        <div v-else class="skill-detail-empty">
          <NEmpty description="选择一个技能查看详情" />
        </div>
      </NSpin>
    </NDrawerContent>
  </NDrawer>
</template>

<style scoped>
.skill-detail-header {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 2px;
}

.skill-detail-title {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.4;
}

.skill-detail-subtitle {
  color: var(--desktop-soft);
  font-size: 11px;
  line-height: 1.4;
}

.skill-detail-shell {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 14px;
}

.skill-detail-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.skill-detail-section-title {
  color: var(--desktop-soft);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
}

.skill-detail-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.skill-detail-description {
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.65;
}

.skill-detail-grid {
  display: grid;
  gap: 10px;
  grid-template-columns: repeat(2, minmax(0, 1fr));
}

.skill-detail-field {
  min-width: 0;
}

.skill-detail-label {
  color: var(--desktop-soft);
  font-size: 10px;
  line-height: 1.4;
  text-transform: uppercase;
}

.skill-detail-value {
  margin-top: 2px;
  color: var(--desktop-text);
  font-size: 12px;
  line-height: 1.55;
  word-break: break-word;
}

.skill-detail-link {
  color: var(--desktop-brand-strong);
}

.skill-detail-tags,
.skill-detail-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.skill-detail-tag,
.skill-detail-pill {
  color: var(--desktop-soft);
  font-size: 11px;
  line-height: 1.5;
}

.skill-detail-list-label {
  color: var(--desktop-muted);
  font-size: 11px;
}

.skill-detail-pill-warning,
.skill-detail-warning {
  color: rgb(180 83 9);
}

.skill-detail-path,
.skill-detail-version-row {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.6;
}

.skill-env-row {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 6px 0;
}

.skill-env-meta {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.5;
}

.skill-env-key {
  color: var(--desktop-text);
  font-weight: 600;
}

.skill-env-raw-key {
  color: var(--desktop-soft);
  font-family: var(--desktop-font-mono, 'JetBrains Mono', monospace);
  font-size: 11px;
  line-height: 1.4;
}

.skill-env-description {
  color: var(--desktop-soft);
  font-size: 12px;
  line-height: 1.5;
}

.skill-env-link {
  color: var(--desktop-accent, #2563eb);
  font-size: 12px;
  text-decoration: none;
}

.skill-env-actions {
  display: grid;
  gap: 6px;
  grid-template-columns: minmax(0, 1fr) auto auto;
}

.skill-detail-empty {
  padding: 20px;
}

@media (max-width: 720px) {
  .skill-detail-grid,
  .skill-env-actions {
    grid-template-columns: minmax(0, 1fr);
  }

  .skill-detail-path,
  .skill-detail-version-row,
  .skill-env-meta {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
