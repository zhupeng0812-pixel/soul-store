<script setup lang="ts">
import { computed } from 'vue'
import { NPopover, NSpin, NTooltip } from 'naive-ui'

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
  ) => 'idle' | 'loading' | 'cached' | 'fresh' | 'error'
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

function getVisibleBranchPath(segmentPath: string) {
  if (props.popoverAnchorPath !== segmentPath) return segmentPath
  return props.popoverPath || segmentPath
}

function isPopoverVisible(segmentPath: string) {
  return props.popoverAnchorPath === segmentPath && props.popoverPath !== null
}

function getDirectoryOptionsForSegment(segmentPath: string): BreadcrumbPopoverOption[] {
  return props.getDirectoryOptions(getVisibleBranchPath(segmentPath)) as BreadcrumbPopoverOption[]
}

function getDirectoryStatusForSegment(segmentPath: string) {
  return props.getDirectoryStatus(getVisibleBranchPath(segmentPath))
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

function isLoadingSegment(segmentPath: string) {
  return getDirectoryStatusForSegment(segmentPath) === 'loading'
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
            <span class="truncate">{{ segment.label }}</span>
            <button
              type="button"
              class="desktop-file-breadcrumb__menu-close"
              @click="emit('close-directory')"
            >
              关闭
            </button>
          </div>
          <div class="desktop-file-breadcrumb__menu-body">
            <div
              v-if="isLoadingSegment(segment.relativePath)"
              class="desktop-file-breadcrumb__empty flex items-center gap-1.5"
            >
              <NSpin size="small" />
              <span>加载目录中…</span>
            </div>
            <div
              v-else-if="!getDirectoryOptionsForSegment(segment.relativePath).length"
              class="desktop-file-breadcrumb__empty"
            >
              暂无可选目录
            </div>
            <template v-else>
              <button
                v-for="option in getDirectoryOptionsForSegment(segment.relativePath)"
                :key="optionKey(option)"
                type="button"
                class="desktop-file-breadcrumb__menu-item"
                @click="handleSelect(option.relativePath ?? option.value, option)"
              >
                <span class="truncate">{{ String(option.label || option.value || option.relativePath || '') }}</span>
                <span v-if="option.kind === 'dir'" class="desktop-file-breadcrumb__menu-item-arrow">/</span>
              </button>
            </template>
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
