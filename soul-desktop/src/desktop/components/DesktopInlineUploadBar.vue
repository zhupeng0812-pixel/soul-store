<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(defineProps<{
  visible?: boolean
  progress?: number
  finalizing?: boolean
  disabled?: boolean
}>(), {
  visible: false,
  progress: 0,
  finalizing: false,
  disabled: false,
})

const emit = defineEmits<{
  (e: 'cancel'): void
}>()

const clampedProgress = computed(() => {
  const normalized = Number.isFinite(props.progress) ? Math.max(0, Math.min(1, props.progress)) : 0
  if (!props.finalizing) return normalized
  return Math.max(normalized, 0.96)
})

function handleCancel() {
  if (props.disabled) return
  emit('cancel')
}
</script>

<template>
  <transition name="desktop-inline-upload-bar-fade">
    <div v-if="visible" class="desktop-inline-upload-bar" :class="{ 'is-finalizing': finalizing }">
      <div
        class="desktop-inline-upload-bar__track"
        aria-label="上传进度"
        role="progressbar"
        :aria-valuenow="Math.round(clampedProgress * 100)"
        aria-valuemin="0"
        aria-valuemax="100"
      >
        <div class="desktop-inline-upload-bar__fill" :style="{ transform: `scaleX(${clampedProgress})` }">
          <span class="desktop-inline-upload-bar__sheen" aria-hidden="true" />
        </div>
      </div>
      <button
        type="button"
        class="desktop-inline-upload-bar__cancel"
        :disabled="disabled"
        aria-label="取消上传"
        title="取消上传"
        @click="handleCancel"
      >
        <svg viewBox="0 0 12 12" aria-hidden="true">
          <path d="M2 2L10 10" />
          <path d="M10 2L2 10" />
        </svg>
      </button>
    </div>
  </transition>
</template>

<style scoped>
.desktop-inline-upload-bar {
  display: inline-flex;
  width: min(220px, 100%);
  align-items: center;
  gap: 8px;
  border: 1px solid color-mix(in srgb, var(--desktop-border) 88%, white 12%);
  border-radius: 999px;
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.92), rgba(246, 249, 247, 0.94));
  box-shadow:
    0 10px 26px rgba(15, 23, 42, 0.08),
    inset 0 1px 0 rgba(255, 255, 255, 0.72);
  padding: 6px 7px 6px 8px;
  backdrop-filter: blur(18px);
}

.desktop-inline-upload-bar__track {
  position: relative;
  height: 6px;
  flex: 1 1 auto;
  overflow: hidden;
  border-radius: 999px;
  background: linear-gradient(90deg, rgba(15, 23, 42, 0.08), rgba(15, 23, 42, 0.12));
}

.desktop-inline-upload-bar__fill {
  position: absolute;
  inset: 0;
  transform-origin: left center;
  border-radius: inherit;
  background:
    linear-gradient(
      90deg,
      color-mix(in srgb, var(--desktop-brand) 70%, white 30%),
      var(--desktop-brand-strong)
    );
  box-shadow:
    0 0 0 1px color-mix(in srgb, var(--desktop-brand) 10%, transparent),
    0 0 14px color-mix(in srgb, var(--desktop-brand) 22%, transparent);
  transition: transform 180ms linear;
}

.desktop-inline-upload-bar__sheen {
  position: absolute;
  top: 0;
  bottom: 0;
  width: 44px;
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0) 0%,
    rgba(255, 255, 255, 0.14) 34%,
    rgba(255, 255, 255, 0.44) 50%,
    rgba(255, 255, 255, 0.14) 66%,
    rgba(255, 255, 255, 0) 100%
  );
  animation: desktop-inline-upload-bar-sheen 1.5s linear infinite;
  mix-blend-mode: screen;
}

.desktop-inline-upload-bar__cancel {
  display: inline-flex;
  width: 16px;
  height: 16px;
  flex: 0 0 auto;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: color-mix(in srgb, var(--desktop-soft) 72%, var(--desktop-text) 28%);
  cursor: pointer;
  transition:
    color 160ms ease,
    background-color 160ms ease,
    opacity 160ms ease;
}

.desktop-inline-upload-bar__cancel:hover {
  background: color-mix(in srgb, var(--desktop-border) 65%, white 35%);
  color: var(--desktop-text);
}

.desktop-inline-upload-bar__cancel:disabled {
  cursor: default;
  opacity: 0.4;
}

.desktop-inline-upload-bar__cancel svg {
  width: 10px;
  height: 10px;
  stroke: currentColor;
  stroke-width: 1.5;
  stroke-linecap: round;
}

.is-finalizing .desktop-inline-upload-bar__fill {
  filter: saturate(0.92);
}

.is-finalizing .desktop-inline-upload-bar__sheen {
  animation-duration: 2.2s;
  opacity: 0.72;
}

.desktop-inline-upload-bar-fade-enter-active,
.desktop-inline-upload-bar-fade-leave-active {
  transition:
    opacity 180ms ease,
    transform 180ms ease;
}

.desktop-inline-upload-bar-fade-enter-from,
.desktop-inline-upload-bar-fade-leave-to {
  opacity: 0;
  transform: translateY(2px) scale(0.985);
}

@keyframes desktop-inline-upload-bar-sheen {
  0% {
    transform: translateX(-140%);
  }

  100% {
    transform: translateX(260%);
  }
}
</style>
