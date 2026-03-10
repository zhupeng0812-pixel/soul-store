<script setup lang="ts">
import { computed } from 'vue'

type IconName =
  | 'app'
  | 'home'
  | 'workspaces'
  | 'skills'
  | 'cloud'
  | 'settings'
  | 'plus'
  | 'refresh'
  | 'handoff'
  | 'paperclip'
  | 'trash'
  | 'upload'
  | 'sidebar-open'
  | 'sidebar-close'
  | 'minus'
  | 'maximize'
  | 'close'

const props = withDefaults(defineProps<{
  name: IconName
  size?: number
  strokeWidth?: number
}>(), {
  size: 18,
  strokeWidth: 1.8,
})

const paths = computed(() => {
  switch (props.name) {
    case 'app':
      return [
        'M5 5h6v6H5z',
        'M13 5h6v6h-6z',
        'M5 13h6v6H5z',
        'M13 13h6v6h-6z',
      ]
    case 'home':
      return [
        'M3 10.5 12 3l9 7.5',
        'M5.5 9.5V20h13V9.5',
      ]
    case 'workspaces':
      return [
        'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z',
      ]
    case 'skills':
      return [
        'M12 3 9.5 8.5 4 11l5.5 2.5L12 19l2.5-5.5L20 11l-5.5-2.5L12 3z',
      ]
    case 'cloud':
      return [
        'M17.5 19H9a7 7 0 1 1 2.67-13.467A10 10 0 1 1 17.5 19Z',
      ]
    case 'settings':
      return [
        'M12 8.5A3.5 3.5 0 1 0 12 15.5 3.5 3.5 0 1 0 12 8.5z',
        'M19.4 15a1 1 0 0 0 .2 1.1l.1.1a1 1 0 0 1 0 1.4l-1 1a1 1 0 0 1-1.4 0l-.1-.1a1 1 0 0 0-1.1-.2 1 1 0 0 0-.6.9V20a1 1 0 0 1-1 1h-1.5a1 1 0 0 1-1-1v-.2a1 1 0 0 0-.7-1 1 1 0 0 0-1.1.2l-.1.1a1 1 0 0 1-1.4 0l-1-1a1 1 0 0 1 0-1.4l.1-.1a1 1 0 0 0 .2-1.1 1 1 0 0 0-.9-.6H4a1 1 0 0 1-1-1v-1.5a1 1 0 0 1 1-1h.2a1 1 0 0 0 1-.7 1 1 0 0 0-.2-1.1l-.1-.1a1 1 0 0 1 0-1.4l1-1a1 1 0 0 1 1.4 0l.1.1a1 1 0 0 0 1.1.2 1 1 0 0 0 .6-.9V4a1 1 0 0 1 1-1h1.5a1 1 0 0 1 1 1v.2a1 1 0 0 0 .7 1 1 1 0 0 0 1.1-.2l.1-.1a1 1 0 0 1 1.4 0l1 1a1 1 0 0 1 0 1.4l-.1.1a1 1 0 0 0-.2 1.1 1 1 0 0 0 .9.6H20a1 1 0 0 1 1 1v1.5a1 1 0 0 1-1 1h-.2a1 1 0 0 0-1 .7z',
      ]
    case 'plus':
      return ['M12 5v14', 'M5 12h14']
    case 'refresh':
      return [
        'M21 12a9 9 0 1 1-2.64-6.36',
        'M21 3v6h-6',
      ]
    case 'handoff':
      return [
        'M15 8h4a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-4',
        'M9 16l-4-4 4-4',
        'M5 12h11',
      ]
    case 'paperclip':
      return [
        'm21.44 11.05-8.49 8.49a5 5 0 0 1-7.07-7.07l8.49-8.48a3 3 0 1 1 4.24 4.24l-8.48 8.49a1 1 0 0 1-1.42-1.42l8.49-8.48',
      ]
    case 'trash':
      return [
        'M4 7h16',
        'M10 11v6',
        'M14 11v6',
        'M6 7l1 13a2 2 0 0 0 2 2h6a2 2 0 0 0 2-2l1-13',
        'M9 7V4h6v3',
      ]
    case 'upload':
      return [
        'M12 16V5',
        'm5 5-5-5-5 5',
        'M5 19h14',
      ]
    case 'sidebar-open':
      return [
        'M4 5h16v14H4z',
        'M9 5v14',
        'm13-7-3-3v6l3-3z',
      ]
    case 'sidebar-close':
      return [
        'M4 5h16v14H4z',
        'M9 5v14',
        'm12 12 3-3-3-3',
      ]
    case 'minus':
      return ['M5 12h14']
    case 'maximize':
      return ['M5 5h14v14H5z']
    case 'close':
      return ['m6 6 12 12', 'm18 6-12 12']
  }
})
</script>

<template>
  <svg
    :width="size"
    :height="size"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-linecap="round"
    stroke-linejoin="round"
    :stroke-width="strokeWidth"
    aria-hidden="true"
  >
    <path v-for="pathValue in paths" :key="pathValue" :d="pathValue" />
  </svg>
</template>
