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
        <div class="desktop-inline-upload-bar__fill" :style="{ width: `${clampedProgress * 100}%` }">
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
  display: flex;
  position: relative;
  width: 100%;
  align-items: center;
  gap: 0;
  min-height: 16px;
  padding: 0;
}

.desktop-inline-upload-bar__track {
  position: relative;
  height: 8px;
  flex: 1 1 auto;
  overflow: hidden;
  border-radius: 0;
  background: linear-gradient(90deg, rgba(15, 23, 42, 0.09), rgba(15, 23, 42, 0.14));
}

.desktop-inline-upload-bar__fill {
  position: absolute;
  inset: 0 auto 0 0;
  border-radius: 0;
  background:
    linear-gradient(
      90deg,
      color-mix(in srgb, var(--desktop-brand) 70%, white 30%),
      var(--desktop-brand-strong)
    );
  box-shadow:
    0 0 0 1px color-mix(in srgb, var(--desktop-brand) 10%, transparent),
    0 0 14px color-mix(in srgb, var(--desktop-brand) 22%, transparent);
  transition: width 180ms linear;
}

.desktop-inline-upload-bar__sheen {
  position: absolute;
  top: 0;
  bottom: 0;
  right: -18px;
  width: 34px;
  background: linear-gradient(
    90deg,
    rgba(255, 255, 255, 0) 0%,
    rgba(255, 255, 255, 0.16) 34%,
    rgba(255, 255, 255, 0.52) 50%,
    rgba(255, 255, 255, 0.16) 66%,
    rgba(255, 255, 255, 0) 100%
  );
  animation: desktop-inline-upload-bar-sheen 1.1s ease-in-out infinite alternate;
  filter: blur(1px);
  mix-blend-mode: screen;
}

.desktop-inline-upload-bar__cancel {
  display: inline-flex;
  position: absolute;
  top: 50%;
  right: 0;
  width: 16px;
  height: 16px;
  align-items: center;
  justify-content: center;
  border: 0;
  border-radius: 999px;
  background: transparent;
  color: color-mix(in srgb, var(--desktop-soft) 72%, var(--desktop-text) 28%);
  cursor: pointer;
  opacity: 0;
  pointer-events: none;
  transition:
    color 160ms ease,
    background-color 160ms ease,
    opacity 160ms ease,
    transform 160ms ease;
  transform: translateY(-50%) scale(0.92);
}

.desktop-inline-upload-bar:hover .desktop-inline-upload-bar__cancel,
.desktop-inline-upload-bar:focus-within .desktop-inline-upload-bar__cancel {
  opacity: 1;
  pointer-events: auto;
  transform: translateY(-50%) scale(1);
}

.desktop-inline-upload-bar:hover .desktop-inline-upload-bar__cancel:disabled,
.desktop-inline-upload-bar:focus-within .desktop-inline-upload-bar__cancel:disabled {
  opacity: 0.4;
  cursor: default;
}

.desktop-inline-upload-bar__cancel:hover {
  background: color-mix(in srgb, var(--desktop-border) 65%, white 35%);
  color: var(--desktop-text);
}

.desktop-inline-upload-bar__cancel:disabled {
  cursor: default;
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
    transform: translateX(-6px);
  }

  100% {
    transform: translateX(4px);
  }
}
</style>
