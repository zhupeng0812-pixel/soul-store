<script setup lang="ts">
import { computed } from 'vue'
import type { DesktopIconName } from './desktop-icon-names'

const props = withDefaults(defineProps<{
  name: DesktopIconName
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
    case 'command':
      return [
        'M4 6h16v12H4z',
        'm8 10 2 2-2 2',
        'M13 14h3.5',
      ]
    case 'feedback':
      return [
        'M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z',
        'M12 8v6',
        'M9 11h6',
      ]
    case 'home':
      return [
        'M3 10.5 12 3l9 7.5',
        'M5.5 9.5V20h13V9.5',
      ]
    case 'search':
      return [
        'M11 19a8 8 0 1 1 0-16a8 8 0 0 1 0 16z',
        'm21 21-4.35-4.35',
      ]
    case 'eye':
      return [
        'M2.5 12s3.75-6.5 9.5-6.5s9.5 6.5 9.5 6.5S17.75 18.5 12 18.5S2.5 12 2.5 12Z',
        'M12 15.25a3.25 3.25 0 1 0 0-6.5a3.25 3.25 0 0 0 0 6.5Z',
      ]
    case 'pin':
      return [
        'M9 4h6l-1.2 4.2 3.2 3.3H7.1l3.1-3.3L9 4z',
        'M12 11.5V20',
      ]
    case 'keyboard':
      return [
        'M3 8a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z',
        'M7 11h2',
        'M11 11h2',
        'M15 11h2',
        'M7 15h10',
      ]
    case 'quick-open':
      return [
        'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z',
        'M13 11h5',
        'm15 9 3 2-3 2',
      ]
    case 'workspaces':
      return [
        'M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7z',
      ]
    case 'primary':
      return [
        'M4 7a2 2 0 0 1 2-2h4l2 2h6a2 2 0 0 1 2 2v2',
        'M12 10.2l1.3 2.65 2.92.42-2.11 2.06.5 2.9L12 16.85 9.39 18.23l.5-2.9-2.11-2.06 2.92-.42L12 10.2z',
        'M4 11v6a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-1.5',
      ]
    case 'skills':
      return [
        'M12 3 9.5 8.5 4 11l5.5 2.5L12 19l2.5-5.5L20 11l-5.5-2.5L12 3z',
      ]
    case 'cloud':
      return [
        'M17.5 19H9a7 7 0 1 1 2.67-13.467A10 10 0 1 1 17.5 19Z',
      ]
    case 'cron':
      return [
        'M12 7v5l3 2',
        'M21 12a9 9 0 1 1-18 0a9 9 0 0 1 18 0Z',
      ]
    case 'runtime':
      return [
        'M4 6h16v12H4z',
        'M8 10h4',
        'M8 14h8',
        'm15 10 2 2-2 2',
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
    case 'download':
      return [
        'M12 4v11',
        'm7 10 5 5 5-5',
        'M5 20h14',
      ]
    case 'share':
      return [
        'M18 8a3 3 0 1 0 0-6 3 3 0 0 0 0 6z',
        'M6 15a3 3 0 1 0 0 6 3 3 0 0 0 0-6z',
        'M18 16a3 3 0 1 0 0 6 3 3 0 0 0 0-6z',
        'M8.59 16.51 15.42 19.49',
        'M15.41 4.51 8.59 7.49',
      ]
    case 'copy':
      return [
        'M9 9a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2h-8a2 2 0 0 1-2-2z',
        'M5 15H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v1',
      ]
    case 'edit':
      return [
        'M4 20h4l10.5-10.5-4-4L4 16v4',
        'm12.5 6.5 4 4',
        'M14.5 4.5l4 4',
      ]
    case 'quote':
      return [
        'M9.5 9A2.5 2.5 0 0 0 7 11.5V15h4v-3H9.2A1.7 1.7 0 0 1 11 10.3V9z',
        'M17.5 9A2.5 2.5 0 0 0 15 11.5V15h4v-3h-1.8A1.7 1.7 0 0 1 19 10.3V9z',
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
    case 'upload-file':
      return [
        'M14 3v4a1 1 0 0 0 1 1h4',
        'M17 21H7a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h7l5 5v11a2 2 0 0 1-2 2',
        'M12 17v-7',
        'm9.5 13.5 2.5-2.5 2.5 2.5',
      ]
    case 'paperclip':
      return [
        'M21.44 11.05l-9.19 9.19a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.82-2.82l8.48-8.48',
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
    case 'layout-single':
      return [
        'M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z',
        'M7.5 9.5h9',
        'M7.5 12h7',
        'M7.5 14.5H15',
      ]
    case 'layout-split':
      return [
        'M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z',
        'M12 7.5v9',
        'M7.5 9.5h2',
        'M7.5 12h2',
        'M14.5 9.5h2',
        'M14.5 12h2',
      ]
    case 'layout-browser':
      return [
        'M5 5h14a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z',
        'M8.5 7.5v9',
        'M6 9.5h1.5',
        'M6 12h1.5',
        'M6 14.5h1.5',
        'M11 9.5h6',
        'M11 12h5',
        'M11 14.5h6',
      ]
    case 'minus':
      return ['M5 12h14']
    case 'fit-screen':
      return [
        'M9 9V4.5',
        'M9 9H4.5',
        'M9 9 3.75 3.75',
        'M9 15v4.5',
        'M9 15H4.5',
        'M9 15l-5.25 5.25',
        'M15 9h4.5',
        'M15 9V4.5',
        'M15 9l5.25-5.25',
        'M15 15h4.5',
        'M15 15v4.5',
        'M15 15 20.25 20.25',
      ]
    case 'rotate-left':
      return ['M19.95 11a8 8 0 1 0 -.5 4m.5 5v-5h-5']
    case 'rotate-right':
      return ['M4.05 11a8 8 0 1 1 .5 4m-.5 5v-5h5']
    case 'format-bold':
      return [
        'M7 5h6a3.5 3.5 0 1 1 0 7H7z',
        'M7 12h7a3.5 3.5 0 1 1 0 7H7z',
        'M7 5v14',
      ]
    case 'format-underline':
      return [
        'M7 4v7a5 5 0 0 0 10 0V4',
        'M5 20h14',
      ]
    case 'format-italic':
      return [
        'M11 4h8',
        'M5 20h8',
        'M14 4L10 20',
      ]
    case 'format-strike':
      return [
        'M5 12h14',
        'M8 6h8',
        'M8 18h8',
      ]
    case 'format-heading':
      return [
        'M4 5v14',
        'M10 5v14',
        'M4 12h6',
        'M16 5v14',
        'M20 5v14',
        'M16 12h4',
      ]
    case 'format-superscript':
      return [
        'm4 18 6-6',
        'm10 18-6-6',
        'M14 8h5',
        'M17 5v6',
      ]
    case 'format-subscript':
      return [
        'm4 12 6 6',
        'm10 12-6 6',
        'M14 19h5',
        'M17 13v6',
      ]
    case 'list-unordered':
      return [
        'M4 5h2v2H4z',
        'M4 11h2v2H4z',
        'M4 17h2v2H4z',
        'M9 6h11',
        'M9 12h11',
        'M9 18h11',
      ]
    case 'list-ordered':
      return [
        'M4 6h2',
        'M4 12h2',
        'M4 18h2',
        'M3.5 9h3',
        'M3.5 15h3',
        'M9 6h11',
        'M9 12h11',
        'M9 18h11',
      ]
    case 'list-task':
      return [
        'm4 6 1.5 1.5L8 5',
        'm4 12 1.5 1.5L8 11',
        'm4 18 1.5 1.5L8 17',
        'M10 6h10',
        'M10 12h10',
        'M10 18h10',
      ]
    case 'code-inline':
      return [
        'm8 8-4 4 4 4',
        'm16 8 4 4-4 4',
        'M13 6l-2 12',
      ]
    case 'code-block':
      return [
        'M4 7h16v10H4z',
        'm8 10-2 2 2 2',
        'M13 14h3',
      ]
    case 'link':
      return [
        'M10 13a4 4 0 0 1 0-6l2-2a4 4 0 0 1 6 6l-1 1',
        'M14 11a4 4 0 0 1 0 6l-2 2a4 4 0 0 1-6-6l1-1',
        'M9 12h6',
      ]
    case 'image':
      return [
        'M4 6h16v12H4z',
        'M8 10h1',
        'M6 16l4-4 3 3 3-4 2 5',
      ]
    case 'table':
      return [
        'M4 6h16v12H4z',
        'M4 10h16',
        'M4 14h16',
        'M10 6v12',
        'M16 6v12',
      ]
    case 'divider':
      return [
        'M4 12h16',
        'M7 8h10',
        'M7 16h10',
      ]
    case 'save':
      return [
        'M5 5h11l3 3v11H5z',
        'M8 5v5h6',
        'M8 19v-6h8',
      ]
    case 'save-file':
      return [
        'M6 4h10l4 4v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2',
        'M10 14a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
        'M14 4v4H8V4',
      ]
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
