<script setup lang="ts">
import { computed } from 'vue'
import { resolveFileTreeIcon } from '../utils/file-tree-icon-theme'

const props = withDefaults(defineProps<{
  name: string
  path: string
  previewKind?: string
  isDir: boolean
  size?: number
}>(), {
  previewKind: '',
  size: 14,
})

const resolvedIcon = computed(() =>
  resolveFileTreeIcon({
    name: props.name,
    path: props.path,
    previewKind: props.previewKind,
    isDir: props.isDir,
  }),
)

const iconStyle = computed(() => {
  const sizePx = `${props.size}px`
  return {
    width: sizePx,
    height: sizePx,
    minWidth: sizePx,
    fontSize: sizePx,
    color: resolvedIcon.value.color,
  }
})
</script>

<template>
  <span
    class="desktop-seti-file-icon"
    :class="resolvedIcon.kind === 'font' ? 'desktop-seti-file-icon--font' : 'desktop-seti-file-icon--svg'"
    :style="iconStyle"
    aria-hidden="true"
  >
    <template v-if="resolvedIcon.kind === 'font'">
      {{ resolvedIcon.glyph }}
    </template>
    <span
      v-else
      class="desktop-seti-file-icon__svg"
      v-html="resolvedIcon.svg"
    />
  </span>
</template>

<style scoped>
@font-face {
  font-family: 'DesktopVSCodeSeti';
  src: url('../../assets/vscode-seti.woff') format('woff');
  font-weight: normal;
  font-style: normal;
  font-display: block;
}

.desktop-seti-file-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  line-height: 1;
  vertical-align: middle;
}

.desktop-seti-file-icon--font {
  font-family: 'DesktopVSCodeSeti', sans-serif;
  font-style: normal;
  font-weight: normal;
  speak: never;
}

.desktop-seti-file-icon__svg {
  display: inline-flex;
  width: 100%;
  height: 100%;
}

.desktop-seti-file-icon__svg :deep(svg) {
  display: block;
  width: 100%;
  height: 100%;
  fill: currentColor;
}
</style>
