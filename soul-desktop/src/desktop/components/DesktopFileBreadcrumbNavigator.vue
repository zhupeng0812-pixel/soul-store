<script setup lang="ts">
import { computed } from 'vue'
import { NCascader, NSpin, NTooltip } from 'naive-ui'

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
  popoverRootPath: string | null
  popoverStatus: 'idle' | 'loading' | 'cached' | 'fresh' | 'error'
  popoverOptions: Record<string, unknown>[]
  pendingSaveFailures: Record<string, { message: string }>
}>()

const emit = defineEmits<{
  (e: 'open-directory', path: string): void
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

const cascaderOptions = computed(() => props.popoverOptions as BreadcrumbPopoverOption[])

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

function handleSelect(value: unknown, option: unknown) {
  const path = resolveOptionPath(value, option)
  if (path == null) return

  if (isDirectoryOption(option)) {
    emit('open-directory', path)
    return
  }

  emit('select-file', path)
}
</script>

<template>
  <div class="desktop-file-breadcrumb flex min-w-0 items-center gap-1.5">
    <template v-for="segment in directorySegments" :key="segment.relativePath">
      <button
        v-if="segment.kind === 'dir'"
        type="button"
        class="desktop-file-breadcrumb__segment"
        @click="emit('open-directory', segment.relativePath)"
      >
        {{ segment.label }}
      </button>
    </template>

    <template v-if="terminalSegment">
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

    <div class="desktop-file-breadcrumb__popover-anchor">
      <NCascader
        class="desktop-file-breadcrumb__cascader"
        size="small"
        placement="bottom-start"
        remote
        check-strategy="child"
        :virtual-scroll="false"
        placeholder=""
        :value="popoverRootPath ?? undefined"
        :options="cascaderOptions"
        :show="popoverRootPath !== null"
        :disabled="popoverStatus === 'loading'"
        @update:value="(value, option) => { void handleSelect(value, option) }"
      >
        <template #empty>
          <div class="desktop-file-breadcrumb__empty flex items-center gap-1.5">
            <NSpin v-if="popoverStatus === 'loading'" size="small" />
            <span>
              {{ popoverStatus === 'loading' ? '加载目录中…' : '暂无可选目录' }}
            </span>
          </div>
        </template>
      </NCascader>
    </div>
  </div>
</template>
