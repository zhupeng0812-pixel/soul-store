<script setup lang="ts">
import type {
  DesktopTextContextMenuAction,
  DesktopTextContextMenuItem,
} from '../utils/text-context-menu'

const props = defineProps<{
  show: boolean
  x: number
  y: number
  options: DesktopTextContextMenuItem[]
}>()

const emit = defineEmits<{
  (e: 'select', key: DesktopTextContextMenuAction): void
  (e: 'close'): void
}>()
</script>

<template>
  <Teleport to="body">
    <div
      v-if="props.show"
      class="desktop-context-menu-backdrop fixed inset-0 z-[2400]"
      @mousedown="emit('close')"
      @contextmenu.prevent="emit('close')"
    >
      <div
        class="desktop-context-menu absolute min-w-[168px] overflow-hidden rounded-2xl border border-[var(--desktop-border)] bg-[rgba(255,255,255,0.96)] p-1 shadow-[0_18px_48px_rgba(20,24,31,0.18)] backdrop-blur"
        :style="{ left: `${props.x}px`, top: `${props.y}px` }"
        @mousedown.stop
        @click.stop
        @contextmenu.prevent
      >
        <button
          v-for="item in props.options"
          :key="item.key"
          type="button"
          class="flex w-full items-center rounded-xl px-3 py-2 text-left text-[13px] transition"
          :class="item.disabled
            ? 'cursor-not-allowed text-[var(--desktop-soft)] opacity-60'
            : 'text-[var(--desktop-text)] hover:bg-[var(--desktop-brand-soft)] hover:text-[var(--desktop-brand-strong)]'"
          :disabled="item.disabled"
          @click="emit('select', item.key)"
        >
          {{ item.label }}
        </button>
      </div>
    </div>
  </Teleport>
</template>
