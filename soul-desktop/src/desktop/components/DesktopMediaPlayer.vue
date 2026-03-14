<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { NButton, NTag } from 'naive-ui'
import type { DesktopFileContent } from '../types'
import DesktopIcon from './DesktopIcon.vue'

const props = withDefaults(defineProps<{
  file: DesktopFileContent
  fileName: string
  filePath?: string
  sourceLabel?: string
  actionHint?: string
  showFullscreenButton?: boolean
}>(), {
  filePath: '',
  sourceLabel: '',
  actionHint: '可使用顶部操作继续处理。',
  showFullscreenButton: false,
})

const emit = defineEmits<{
  (e: 'retry'): void
}>()

const mediaRef = ref<HTMLMediaElement | null>(null)
const playerState = ref<'ready' | 'too_large' | 'unsupported_codec' | 'error'>('ready')
const playerMessage = ref('')
const renderKey = ref(0)

const isAudio = computed(() => props.file.kind === 'audio')
const isVideo = computed(() => props.file.kind === 'video')
const formatLabel = computed(() => {
  const mimeType = String(props.file.mimeType || '')
  if (mimeType) {
    return mimeType.split('/').pop()?.toUpperCase() || mimeType.toUpperCase()
  }
  const fileName = String(props.fileName || props.filePath || '')
  const dotIndex = fileName.lastIndexOf('.')
  if (dotIndex >= 0) {
    return fileName.slice(dotIndex + 1).toUpperCase()
  }
  return props.file.kind.toUpperCase()
})

const metaItems = computed(() => {
  const items = [
    { label: '格式', value: formatLabel.value },
    { label: '大小', value: formatBytes(props.file.size) },
  ]
  if (props.sourceLabel) {
    items.push({ label: '来源', value: props.sourceLabel })
  }
  return items
})

function formatBytes(size: number) {
  if (!Number.isFinite(size) || size <= 0) return '0 B'
  if (size < 1024) return `${size} B`
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`
  if (size < 1024 * 1024 * 1024) return `${(size / (1024 * 1024)).toFixed(1)} MB`
  return `${(size / (1024 * 1024 * 1024)).toFixed(1)} GB`
}

function pauseMedia() {
  mediaRef.value?.pause()
}

function resetPlayerState() {
  pauseMedia()
  renderKey.value += 1
  if (props.file.previewState === 'too_large') {
    playerState.value = 'too_large'
    playerMessage.value = props.file.previewMessage || '文件过大，不建议应用内预览。'
    return
  }
  if (!props.file.dataUrl) {
    playerState.value = 'error'
    playerMessage.value = '当前媒体文件暂时不可预览。'
    return
  }
  playerState.value = 'ready'
  playerMessage.value = ''
}

function handleMediaError() {
  const errorCode = mediaRef.value?.error?.code || 0
  if (errorCode === 3 || errorCode === 4) {
    playerState.value = 'unsupported_codec'
    playerMessage.value = '当前环境无法解码该媒体文件，请使用系统播放器打开。'
    return
  }
  playerState.value = 'error'
  playerMessage.value = '媒体加载失败，请重试或使用系统播放器打开。'
}

async function requestFullscreen() {
  if (!isVideo.value || !mediaRef.value) return
  const element = mediaRef.value as HTMLVideoElement & {
    webkitEnterFullscreen?: () => void
    requestFullscreen?: () => Promise<void>
  }
  if (typeof element.requestFullscreen === 'function') {
    await element.requestFullscreen()
    return
  }
  if (typeof element.webkitEnterFullscreen === 'function') {
    element.webkitEnterFullscreen()
  }
}

watch(
  () => [props.file.kind, props.file.dataUrl, props.file.previewState, props.file.size, props.fileName].join('::'),
  () => {
    resetPlayerState()
  },
  { immediate: true },
)

onBeforeUnmount(() => {
  pauseMedia()
})

defineExpose({
  requestFullscreen,
  pause: pauseMedia,
})
</script>

<template>
  <div class="desktop-media-shell" :class="{ 'desktop-media-shell-video': isVideo }">
    <div class="desktop-media-header">
      <div class="min-w-0">
        <div class="desktop-media-kicker">Media Preview</div>
        <div class="desktop-media-title">{{ fileName || filePath || '媒体文件' }}</div>
        <div v-if="filePath" class="desktop-media-path">{{ filePath }}</div>
      </div>
      <div class="flex shrink-0 items-center gap-2">
        <NTag size="small" :bordered="false" type="info">
          {{ file.kind.toUpperCase() }}
        </NTag>
        <NTag v-if="sourceLabel" size="small" :bordered="false">
          {{ sourceLabel }}
        </NTag>
      </div>
    </div>

    <div v-if="playerState !== 'ready'" class="desktop-media-state">
      <div class="desktop-media-state-badge">{{ file.kind.toUpperCase() }}</div>
      <div class="desktop-media-state-title">
        {{
          playerState === 'too_large'
            ? '文件过大，不建议应用内预览'
            : playerState === 'unsupported_codec'
              ? '当前环境无法解码该媒体文件'
              : '媒体加载失败'
        }}
      </div>
      <div class="desktop-media-state-message">{{ playerMessage || actionHint }}</div>
      <div class="desktop-media-meta-grid">
        <div v-for="item in metaItems" :key="item.label" class="desktop-media-meta-card">
          <div class="desktop-media-meta-label">{{ item.label }}</div>
          <div class="desktop-media-meta-value">{{ item.value }}</div>
        </div>
      </div>
      <div v-if="playerState === 'error'" class="mt-1">
        <NButton size="small" secondary @click="emit('retry')">重试</NButton>
      </div>
      <div class="desktop-media-state-hint">{{ actionHint }}</div>
    </div>

    <div v-else-if="isAudio" class="desktop-audio-card">
      <div class="desktop-audio-cover">
        <div class="desktop-audio-cover-ring">
          <span>AUDIO</span>
        </div>
      </div>
      <div class="desktop-audio-body">
        <div class="desktop-audio-headline">{{ fileName || '音频文件' }}</div>
        <div class="desktop-audio-subtitle">  </div>
        <audio
          :key="renderKey"
          ref="mediaRef"
          class="desktop-media-native"
          :src="file.dataUrl"
          controls
          preload="metadata"
          @error="handleMediaError"
        />
      </div>
    </div>

    <div v-else class="desktop-video-stage">
      <button
        v-if="showFullscreenButton"
        type="button"
        class="desktop-video-fullscreen"
        @click="requestFullscreen"
      >
        <DesktopIcon name="fit-screen" :size="14" />
        <span>全屏</span>
      </button>
      <video
        :key="renderKey"
        ref="mediaRef"
        class="desktop-video-element"
        :src="file.dataUrl"
        controls
        preload="metadata"
        playsinline
        @error="handleMediaError"
      />
    </div>

    <div v-if="playerState === 'ready'" class="desktop-media-meta-grid">
      <div v-for="item in metaItems" :key="item.label" class="desktop-media-meta-card">
        <div class="desktop-media-meta-label">{{ item.label }}</div>
        <div class="desktop-media-meta-value">{{ item.value }}</div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.desktop-media-shell {
  display: flex;
  min-height: 100%;
  flex-direction: column;
  gap: 18px;
  border: 1px solid rgba(35, 30, 28, 0.08);
  border-radius: 28px;
  padding: 20px;
  background:
    radial-gradient(circle at top left, rgba(251, 191, 36, 0.16), transparent 32%),
    linear-gradient(160deg, rgba(22, 28, 36, 0.98), rgba(30, 41, 59, 0.94));
  color: rgba(248, 250, 252, 0.96);
}

.desktop-media-shell-video {
  justify-content: space-between;
}

.desktop-media-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.desktop-media-kicker {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: rgba(226, 232, 240, 0.72);
}

.desktop-media-title {
  margin-top: 8px;
  font-size: 18px;
  font-weight: 700;
  line-height: 1.35;
  word-break: break-word;
}

.desktop-media-path {
  margin-top: 6px;
  font-size: 12px;
  color: rgba(226, 232, 240, 0.68);
  word-break: break-all;
}

.desktop-media-state {
  display: flex;
  min-height: 320px;
  flex: 1;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 12px;
  border: 1px dashed rgba(255, 255, 255, 0.2);
  border-radius: 24px;
  background: rgba(15, 23, 42, 0.42);
  padding: 28px;
  text-align: center;
}

.desktop-media-state-badge {
  border-radius: 999px;
  padding: 6px 10px;
  background: rgba(255, 255, 255, 0.1);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
  text-transform: uppercase;
  color: rgba(248, 250, 252, 0.85);
}

.desktop-media-state-title {
  font-size: 20px;
  font-weight: 700;
}

.desktop-media-state-message {
  max-width: 560px;
  font-size: 14px;
  line-height: 1.7;
  color: rgba(226, 232, 240, 0.76);
}

.desktop-media-state-hint {
  font-size: 12px;
  color: rgba(226, 232, 240, 0.6);
}

.desktop-audio-card {
  display: grid;
  min-height: 320px;
  flex: 1;
  grid-template-columns: minmax(140px, 220px) minmax(0, 1fr);
  gap: 24px;
  align-items: center;
  border-radius: 24px;
  background:
    linear-gradient(135deg, rgba(251, 191, 36, 0.12), transparent 42%),
    rgba(15, 23, 42, 0.32);
  padding: 24px;
}

.desktop-audio-cover {
  display: flex;
  align-items: center;
  justify-content: center;
}

.desktop-audio-cover-ring {
  display: flex;
  height: clamp(132px, 18vw, 188px);
  width: clamp(132px, 18vw, 188px);
  align-items: center;
  justify-content: center;
  border-radius: 999px;
  border: 1px solid rgba(255, 255, 255, 0.14);
  background:
    radial-gradient(circle, rgba(251, 191, 36, 0.24), rgba(251, 191, 36, 0.04) 54%, transparent 55%),
    rgba(255, 255, 255, 0.04);
  box-shadow:
    inset 0 0 0 10px rgba(255, 255, 255, 0.03),
    0 24px 64px rgba(15, 23, 42, 0.32);
}

.desktop-audio-cover-ring span {
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.24em;
  color: rgba(255, 248, 235, 0.88);
}

.desktop-audio-body {
  display: flex;
  min-width: 0;
  flex-direction: column;
  gap: 14px;
}

.desktop-audio-headline {
  font-size: 24px;
  font-weight: 700;
  line-height: 1.3;
  word-break: break-word;
}

.desktop-audio-subtitle {
  font-size: 13px;
  color: rgba(226, 232, 240, 0.72);
}

.desktop-media-native {
  width: 100%;
  border-radius: 16px;
}

.desktop-video-stage {
  position: relative;
  display: flex;
  min-height: 360px;
  flex: 1;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  border-radius: 24px;
  border: 1px solid rgba(255, 255, 255, 0.08);
  background:
    radial-gradient(circle at center, rgba(251, 191, 36, 0.1), transparent 36%),
    rgba(2, 6, 23, 0.75);
  padding: 18px;
}

.desktop-video-element {
  display: block;
  max-height: min(72vh, 720px);
  width: 100%;
  border-radius: 18px;
  background: black;
  object-fit: contain;
}

.desktop-video-fullscreen {
  position: absolute;
  top: 16px;
  right: 16px;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  border: 0;
  border-radius: 999px;
  background: rgba(15, 23, 42, 0.72);
  padding: 9px 12px;
  color: rgba(248, 250, 252, 0.92);
  cursor: pointer;
  transition:
    background 0.18s ease,
    transform 0.18s ease;
}

.desktop-video-fullscreen:hover {
  background: rgba(15, 23, 42, 0.88);
  transform: translateY(-1px);
}

.desktop-media-meta-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
  gap: 12px;
}

.desktop-media-meta-card {
  border-radius: 18px;
  background: rgba(255, 255, 255, 0.06);
  padding: 12px 14px;
}

.desktop-media-meta-label {
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.16em;
  text-transform: uppercase;
  color: rgba(226, 232, 240, 0.6);
}

.desktop-media-meta-value {
  margin-top: 6px;
  font-size: 13px;
  font-weight: 600;
  color: rgba(248, 250, 252, 0.94);
  word-break: break-word;
}

@media (max-width: 960px) {
  .desktop-audio-card {
    grid-template-columns: 1fr;
    justify-items: center;
  }

  .desktop-audio-body {
    width: 100%;
  }

  .desktop-media-header {
    flex-direction: column;
  }
}
</style>
