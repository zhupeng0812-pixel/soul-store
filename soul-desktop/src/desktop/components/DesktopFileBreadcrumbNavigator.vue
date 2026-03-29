<script setup lang="ts">
import { computed } from 'vue'
import { NPopover, NSpin, NTooltip } from 'naive-ui'
import type { DesktopFileNavigationBreadcrumbPopoverStatus } from '../workspace/context'

type BreadcrumbSegment = {
  kind: 'dir' | 'file'
  label: string
  relativePath: string
}

type BreadcrumbPopoverOption = Record<string, unknown> & {
  kind?: 'dir' | 'file'
  label?: string
  relativePath?: string
  value?: string
  children?: BreadcrumbPopoverOption[]
}

const props = defineProps<{
  segments: { kind: 'dir' | 'file'; label: string; relativePath: string }[]
  popoverAnchorPath: string | null
  popoverPath: string | null
  getDirectoryOptions: (path: string | null | undefined) => Record<string, unknown>[]
  getDirectoryStatus: (
    path: string | null | undefined,
  ) => DesktopFileNavigationBreadcrumbPopoverStatus
  pendingSaveFailures: Record<string, { message: string }>
}>()

const emit = defineEmits<{
  (e: 'open-directory', path: string): void
  (e: 'close-directory'): void
  (e: 'load-directory', path: string): void
  (e: 'select-file', path: string): void
}>()

const directorySegments = computed(() =>
  props.segments.filter((segment) => segment.kind === 'dir'),
)

const terminalSegment = computed(() => {
  const segment = props.segments[props.segments.length - 1] as BreadcrumbSegment | undefined
  return segment?.kind === 'file' ? segment : null
})

const currentFailureMessage = computed(() => {
  if (!terminalSegment.value) return ''
  return props.pendingSaveFailures[terminalSegment.value.relativePath]?.message || ''
})

function splitPath(path: string | null | undefined) {
  return String(path || '').split('/').filter(Boolean)
}

function isPopoverVisible(segmentPath: string) {
  return props.popoverAnchorPath === segmentPath && props.popoverPath !== null
}

function getDirectoryOptionsForPath(path: string): BreadcrumbPopoverOption[] {
  return props.getDirectoryOptions(path) as BreadcrumbPopoverOption[]
}

function getDirectoryStatusForPath(path: string) {
  return props.getDirectoryStatus(path)
}

function resolveOptionPath(value: unknown, option: unknown): string | null {
  if (option && typeof option === 'object' && !Array.isArray(option)) {
    const typedOption = option as BreadcrumbPopoverOption
    const resolvedPath = typedOption.relativePath ?? typedOption.value ?? value
    if (resolvedPath == null) return null
    return String(resolvedPath)
  }

  if (value == null) return null
  return String(value)
}

function isDirectoryOption(option: unknown) {
  if (Array.isArray(option)) {
    const lastOption = option[option.length - 1]
    return Boolean(
      lastOption &&
        typeof lastOption === 'object' &&
        !Array.isArray(lastOption) &&
        (lastOption as BreadcrumbPopoverOption).kind === 'dir',
    )
  }

  return Boolean(
    option &&
      typeof option === 'object' &&
      !Array.isArray(option) &&
      (option as BreadcrumbPopoverOption).kind === 'dir',
  )
}

function handlePopoverShowChange(path: string, show: boolean) {
  if (show) {
    emit('open-directory', path)
    return
  }
  emit('close-directory')
}

function handleSelect(value: unknown, option: unknown) {
  const path = resolveOptionPath(value, option)
  if (path == null) return

  if (isDirectoryOption(option)) {
    emit('load-directory', path)
    return
  }

  emit('select-file', path)
  emit('close-directory')
}

function optionKey(option: BreadcrumbPopoverOption) {
  return String(option.relativePath || option.value || option.label || '')
}

function getVisibleColumnPaths(segmentPath: string) {
  const columnPaths = [segmentPath]
  if (props.popoverAnchorPath !== segmentPath) return columnPaths

  const activePath = String(props.popoverPath || '').trim()
  if (!activePath || activePath === segmentPath) return columnPaths

  const segmentParts = splitPath(segmentPath)
  const activeParts = splitPath(activePath)
  if (
    activeParts.length <= segmentParts.length
    || activeParts.slice(0, segmentParts.length).join('/') !== segmentPath
  ) {
    return columnPaths
  }

  for (let index = segmentParts.length + 1; index <= activeParts.length; index += 1) {
    columnPaths.push(activeParts.slice(0, index).join('/'))
  }

  return columnPaths
}

function getColumnLabel(path: string) {
  const parts = splitPath(path)
  return parts[parts.length - 1] || path
}

function isLoadingColumn(path: string) {
  return getDirectoryStatusForPath(path) === 'loading'
}

function isOptionActive(segmentPath: string, option: BreadcrumbPopoverOption) {
  if (props.popoverAnchorPath !== segmentPath) return false
  const optionPath = resolveOptionPath(option.relativePath ?? option.value, option)
  if (!optionPath) return false
  const currentPath = String(props.popoverPath || '')
  return currentPath === optionPath || currentPath.startsWith(`${optionPath}/`)
}
</script>

<template>
  <div class="desktop-file-breadcrumb flex min-w-0 items-center gap-1.5">
    <template v-for="(segment, index) in directorySegments" :key="segment.relativePath">
      <span v-if="index > 0" class="desktop-file-breadcrumb__separator">/</span>
      <NPopover
        trigger="click"
        placement="bottom-start"
        :show="isPopoverVisible(segment.relativePath)"
        :show-arrow="false"
        :raw="false"
        display-directive="show"
        @update:show="(show) => { void handlePopoverShowChange(segment.relativePath, show) }"
      >
        <template #trigger>
          <button
            type="button"
            class="desktop-file-breadcrumb__segment"
            :aria-expanded="isPopoverVisible(segment.relativePath)"
          >
            {{ segment.label }}
          </button>
        </template>
        <div class="desktop-file-breadcrumb__menu">
          <div class="desktop-file-breadcrumb__menu-header">
            <span class="truncate">{{ getColumnLabel(popoverPath || segment.relativePath) }}</span>
            <button
              type="button"
              class="desktop-file-breadcrumb__menu-close"
              @click="emit('close-directory')"
            >
              关闭
            </button>
          </div>
          <div class="desktop-file-breadcrumb__menu-body">
            <div class="desktop-file-breadcrumb__menu-columns">
              <div
                v-for="columnPath in getVisibleColumnPaths(segment.relativePath)"
                :key="columnPath"
                class="desktop-file-breadcrumb__menu-column"
              >
                <div class="desktop-file-breadcrumb__menu-column-title">
                  {{ getColumnLabel(columnPath) }}
                </div>
                <div
                  v-if="isLoadingColumn(columnPath)"
                  class="desktop-file-breadcrumb__empty flex items-center gap-1.5"
                >
                  <NSpin size="small" />
                  <span>加载目录中…</span>
                </div>
                <div
                  v-else-if="!getDirectoryOptionsForPath(columnPath).length"
                  class="desktop-file-breadcrumb__empty"
                >
                  暂无可选目录
                </div>
                <template v-else>
                  <button
                    v-for="option in getDirectoryOptionsForPath(columnPath)"
                    :key="optionKey(option)"
                    type="button"
                    class="desktop-file-breadcrumb__menu-item"
                    :aria-current="isOptionActive(segment.relativePath, option) ? 'true' : undefined"
                    @click="handleSelect(option.relativePath ?? option.value, option)"
                  >
                    <span class="truncate">
                      {{ String(option.label || option.value || option.relativePath || '') }}
                    </span>
                    <span v-if="option.kind === 'dir'" class="desktop-file-breadcrumb__menu-item-arrow">/</span>
                  </button>
                </template>
              </div>
            </div>
          </div>
        </div>
      </NPopover>
    </template>

    <template v-if="terminalSegment">
      <span v-if="directorySegments.length" class="desktop-file-breadcrumb__separator">/</span>
      <NTooltip v-if="currentFailureMessage" trigger="hover">
        <template #trigger>
          <span class="desktop-file-breadcrumb__current desktop-file-breadcrumb__current--warning">
            {{ terminalSegment.label }}
          </span>
        </template>
        {{ currentFailureMessage }}
      </NTooltip>
      <span v-else class="desktop-file-breadcrumb__current">{{ terminalSegment.label }}</span>
    </template>
  </div>
</template>

<style scoped>
.desktop-file-breadcrumb {
  min-width: 0;
  overflow: hidden;
}

.desktop-file-breadcrumb__separator {
  flex: 0 0 auto;
  color: var(--desktop-soft);
  font-size: 12px;
  line-height: 1;
}

.desktop-file-breadcrumb__segment,
.desktop-file-breadcrumb__current {
  min-width: 0;
  max-width: 14rem;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-size: 12px;
  line-height: 1.4;
}

.desktop-file-breadcrumb__segment {
  border: none;
  background: transparent;
  color: var(--desktop-text);
  padding: 0;
  cursor: pointer;
  border-radius: 6px;
  transition: color 0.16s ease, background-color 0.16s ease;
}

.desktop-file-breadcrumb__segment:hover,
.desktop-file-breadcrumb__segment[aria-expanded='true'] {
  color: var(--desktop-accent);
}

.desktop-file-breadcrumb__segment:focus-visible,
.desktop-file-breadcrumb__menu-close:focus-visible,
.desktop-file-breadcrumb__menu-item:focus-visible {
  outline: 2px solid color-mix(in srgb, var(--desktop-accent) 55%, white 45%);
  outline-offset: 2px;
}

.desktop-file-breadcrumb__current {
  color: var(--desktop-text);
  font-weight: 600;
}

.desktop-file-breadcrumb__current--warning {
  color: color-mix(in srgb, #d97706 72%, var(--desktop-text) 28%);
}

.desktop-file-breadcrumb__menu {
  min-width: 17rem;
  max-width: min(78vw, 56rem);
  overflow: hidden;
  border: 1px solid color-mix(in srgb, var(--desktop-border) 88%, white 12%);
  border-radius: 16px;
  background: color-mix(in srgb, var(--desktop-panel) 94%, white 6%);
  box-shadow: 0 18px 42px rgba(15, 23, 42, 0.16);
  backdrop-filter: blur(18px);
}

.desktop-file-breadcrumb__menu-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 14px 10px;
  border-bottom: 1px solid color-mix(in srgb, var(--desktop-border) 82%, white 18%);
}

.desktop-file-breadcrumb__menu-header > span {
  min-width: 0;
  font-size: 12px;
  font-weight: 700;
  color: var(--desktop-text);
}

.desktop-file-breadcrumb__menu-close {
  flex: 0 0 auto;
  border: none;
  background: transparent;
  padding: 4px 8px;
  border-radius: 999px;
  color: var(--desktop-muted);
  font-size: 12px;
  cursor: pointer;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.desktop-file-breadcrumb__menu-close:hover {
  background: color-mix(in srgb, var(--desktop-surface) 88%, white 12%);
  color: var(--desktop-text);
}

.desktop-file-breadcrumb__menu-body {
  overflow-x: auto;
  overflow-y: hidden;
}

.desktop-file-breadcrumb__menu-columns {
  display: flex;
  align-items: stretch;
  min-height: 13rem;
}

.desktop-file-breadcrumb__menu-column {
  flex: 0 0 14rem;
  min-width: 14rem;
  max-width: 14rem;
  padding: 10px;
}

.desktop-file-breadcrumb__menu-column + .desktop-file-breadcrumb__menu-column {
  border-left: 1px solid color-mix(in srgb, var(--desktop-border) 78%, white 22%);
}

.desktop-file-breadcrumb__menu-column-title {
  margin-bottom: 8px;
  padding: 0 4px;
  font-size: 11px;
  font-weight: 700;
  color: var(--desktop-soft);
  text-transform: uppercase;
  letter-spacing: 0.08em;
}

.desktop-file-breadcrumb__menu-item {
  display: flex;
  width: 100%;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  border: none;
  background: transparent;
  border-radius: 10px;
  padding: 8px 10px;
  text-align: left;
  color: var(--desktop-text);
  cursor: pointer;
  transition: background-color 0.16s ease, color 0.16s ease;
}

.desktop-file-breadcrumb__menu-item + .desktop-file-breadcrumb__menu-item {
  margin-top: 2px;
}

.desktop-file-breadcrumb__menu-item:hover {
  background: color-mix(in srgb, var(--desktop-surface) 86%, white 14%);
}

.desktop-file-breadcrumb__menu-item[aria-current='true'] {
  background: color-mix(in srgb, var(--desktop-accent) 16%, white 84%);
  color: color-mix(in srgb, var(--desktop-accent) 78%, var(--desktop-text) 22%);
}

.desktop-file-breadcrumb__menu-item > span:first-child {
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.desktop-file-breadcrumb__menu-item-arrow {
  flex: 0 0 auto;
  color: var(--desktop-soft);
  font-size: 12px;
}

.desktop-file-breadcrumb__empty {
  padding: 18px 12px;
  color: var(--desktop-muted);
  font-size: 12px;
  line-height: 1.5;
}
</style>
