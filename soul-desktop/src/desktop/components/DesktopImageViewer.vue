<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { NButton, NTooltip } from 'naive-ui'
import DesktopIcon from './DesktopIcon.vue'

const props = withDefaults(defineProps<{
  src: string
  alt?: string
  fitBackground?: string
}>(), {
  alt: '图片预览',
  fitBackground: 'bg-[rgba(250,247,242,0.72)]',
})

const stageRef = ref<HTMLElement | null>(null)
const naturalWidth = ref(0)
const naturalHeight = ref(0)
const stageWidth = ref(0)
const stageHeight = ref(0)
const zoomFactor = ref(1)
const rotation = ref(0)

let resizeObserver: ResizeObserver | null = null

const normalizedRotation = computed(() => {
  const normalized = rotation.value % 360
  return normalized >= 0 ? normalized : normalized + 360
})

const rotatesByQuarterTurn = computed(() => normalizedRotation.value % 180 !== 0)

const fitScale = computed(() => {
  if (!naturalWidth.value || !naturalHeight.value || !stageWidth.value || !stageHeight.value) {
    return 1
  }
  const rotatedWidth = rotatesByQuarterTurn.value ? naturalHeight.value : naturalWidth.value
  const rotatedHeight = rotatesByQuarterTurn.value ? naturalWidth.value : naturalHeight.value
  return Math.min(1, stageWidth.value / rotatedWidth, stageHeight.value / rotatedHeight)
})

const actualScale = computed(() => fitScale.value * zoomFactor.value)
const renderedWidth = computed(() => Math.max(1, Math.round(naturalWidth.value * actualScale.value)))
const renderedHeight = computed(() => Math.max(1, Math.round(naturalHeight.value * actualScale.value)))

const imageBoxStyle = computed(() => {
  if (!naturalWidth.value || !naturalHeight.value) {
    return {}
  }
  const width = rotatesByQuarterTurn.value ? renderedHeight.value : renderedWidth.value
  const height = rotatesByQuarterTurn.value ? renderedWidth.value : renderedHeight.value
  return {
    width: `${width}px`,
    height: `${height}px`,
  }
})

const imageStyle = computed(() => {
  if (!naturalWidth.value || !naturalHeight.value) {
    return {}
  }
  return {
    width: `${renderedWidth.value}px`,
    height: `${renderedHeight.value}px`,
    transform: `rotate(${rotation.value}deg)`,
  }
})

const zoomLabel = computed(() => `${Math.round(actualScale.value * 100)}%`)

function measureStage() {
  const element = stageRef.value
  if (!element) return
  const rect = element.getBoundingClientRect()
  stageWidth.value = Math.max(0, rect.width - 40)
  stageHeight.value = Math.max(0, rect.height - 40)
}

function handleImageLoad(event: Event) {
  const target = event.target as HTMLImageElement | null
  if (!target) return
  naturalWidth.value = target.naturalWidth || target.width || 0
  naturalHeight.value = target.naturalHeight || target.height || 0
  measureStage()
}

function zoomIn() {
  zoomFactor.value = Math.min(zoomFactor.value * 1.2, 8)
}

function zoomOut() {
  zoomFactor.value = Math.max(zoomFactor.value / 1.2, 0.2)
}

function rotateLeft() {
  rotation.value -= 90
}

function rotateRight() {
  rotation.value += 90
}

function resetView() {
  zoomFactor.value = 1
  rotation.value = 0
  measureStage()
}

function handleWheel(event: WheelEvent) {
  if (!event.ctrlKey) return
  event.preventDefault()
  if (event.deltaY < 0) {
    zoomIn()
  } else {
    zoomOut()
  }
}

onMounted(() => {
  measureStage()
  if (typeof ResizeObserver !== 'undefined') {
    resizeObserver = new ResizeObserver(() => {
      measureStage()
    })
    if (stageRef.value) {
      resizeObserver.observe(stageRef.value)
    }
  }
  window.addEventListener('resize', measureStage)
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  resizeObserver = null
  window.removeEventListener('resize', measureStage)
})

watch(
  () => props.src,
  () => {
    naturalWidth.value = 0
    naturalHeight.value = 0
    zoomFactor.value = 1
    rotation.value = 0
    measureStage()
  },
)
</script>

<template>
  <div class="flex h-full min-h-0 flex-col gap-3">
    <div class="flex flex-wrap items-center gap-2">
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle @click="zoomOut">
            <template #icon>
              <DesktopIcon name="minus" :size="14" />
            </template>
          </NButton>
        </template>
        缩小图片
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle @click="zoomIn">
            <template #icon>
              <DesktopIcon name="plus" :size="14" />
            </template>
          </NButton>
        </template>
        放大图片
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle @click="rotateLeft">
            <template #icon>
              <DesktopIcon name="rotate-left" :size="14" />
            </template>
          </NButton>
        </template>
        逆时针旋转 90°
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle @click="rotateRight">
            <template #icon>
              <DesktopIcon name="rotate-right" :size="14" />
            </template>
          </NButton>
        </template>
        顺时针旋转 90°
      </NTooltip>
      <NTooltip trigger="hover">
        <template #trigger>
          <NButton size="small" quaternary circle @click="resetView">
            <template #icon>
              <DesktopIcon name="fit-screen" :size="14" />
            </template>
          </NButton>
        </template>
        恢复适应窗口的查看状态
      </NTooltip>
      <div class="ml-auto text-xs text-[var(--desktop-soft)]">
        缩放 {{ zoomLabel }}
      </div>
    </div>

    <div
      ref="stageRef"
      class="desktop-panel-muted flex-1 min-h-0 overflow-auto rounded-2xl border border-[var(--desktop-border)] p-4"
      :class="fitBackground"
      @wheel.ctrl.prevent="handleWheel"
    >
      <div class="flex min-h-full min-w-full items-center justify-center">
        <div v-if="naturalWidth && naturalHeight" class="relative shrink-0" :style="imageBoxStyle">
          <img
            :src="src"
            :alt="alt"
            class="block select-none rounded-2xl shadow-[0_18px_42px_rgba(23,18,12,0.16)]"
            :style="imageStyle"
            draggable="false"
            @load="handleImageLoad"
          />
        </div>
        <img
          v-else
          :src="src"
          :alt="alt"
          class="max-h-full max-w-full rounded-2xl object-contain opacity-0"
          draggable="false"
          @load="handleImageLoad"
        />
      </div>
    </div>
  </div>
</template>
