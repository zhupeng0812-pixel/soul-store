<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, useAttrs, watch } from 'vue'
import { NTooltip } from 'naive-ui'

type Placement =
  | 'top'
  | 'top-start'
  | 'top-end'
  | 'right'
  | 'right-start'
  | 'right-end'
  | 'bottom'
  | 'bottom-start'
  | 'bottom-end'
  | 'left'
  | 'left-start'
  | 'left-end'

defineOptions({
  inheritAttrs: false,
})

const props = withDefaults(defineProps<{
  content?: string | number | null
  tag?: string
  placement?: Placement
  disabled?: boolean
}>(), {
  content: '',
  tag: 'span',
  placement: 'top',
  disabled: false,
})

const attrs = useAttrs()
const triggerRef = ref<HTMLElement | null>(null)
const overflowed = ref(false)

let resizeObserver: ResizeObserver | null = null

const resolvedContent = computed(() => {
  if (props.content == null) return ''
  return String(props.content)
})

function disconnectResizeObserver() {
  resizeObserver?.disconnect()
  resizeObserver = null
}

function measureOverflow() {
  const element = triggerRef.value
  if (!element) {
    overflowed.value = false
    return
  }
  overflowed.value = element.scrollWidth > element.clientWidth + 1 || element.scrollHeight > element.clientHeight + 1
}

watch(
  triggerRef,
  async (element) => {
    disconnectResizeObserver()
    if (element && typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        measureOverflow()
      })
      resizeObserver.observe(element)
    }
    await nextTick()
    measureOverflow()
  },
  { flush: 'post' },
)

watch(
  resolvedContent,
  async () => {
    await nextTick()
    measureOverflow()
  },
  { flush: 'post' },
)

onMounted(async () => {
  await nextTick()
  measureOverflow()
})

onBeforeUnmount(() => {
  disconnectResizeObserver()
})

function handlePointerEnter() {
  measureOverflow()
}
</script>

<template>
  <NTooltip
    trigger="hover"
    :placement="placement"
    :disabled="disabled || !resolvedContent || !overflowed"
  >
    <template #trigger>
      <component
        :is="tag"
        ref="triggerRef"
        v-bind="attrs"
        @mouseenter="handlePointerEnter"
        @focus="handlePointerEnter"
      >
        <slot>{{ resolvedContent }}</slot>
      </component>
    </template>
    {{ resolvedContent }}
  </NTooltip>
</template>
