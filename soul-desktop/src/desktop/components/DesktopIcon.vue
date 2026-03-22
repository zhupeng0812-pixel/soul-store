<script setup lang="ts">
import { computed, markRaw } from 'vue'
import {
  Bold,
  Clock3,
  Cloud,
  Code,
  Copy,
  Download,
  Eye,
  FilePenLine,
  FileUp,
  FolderOpen,
  FolderOutput,
  FolderSearch,
  Heading,
  House,
  Image,
  Italic,
  Keyboard,
  LayoutGrid,
  LayoutPanelLeft,
  Link,
  List,
  ListOrdered,
  ListTodo,
  MessageSquarePlus,
  Minus,
  MonitorCog,
  PanelLeftClose,
  PanelLeftOpen,
  PanelTopOpen,
  Paperclip,
  PanelsLeftBottom,
  Pencil,
  Pin,
  Plus,
  Puzzle,
  Quote,
  RefreshCw,
  RotateCcw,
  RotateCw,
  Save,
  Scan,
  Search,
  SeparatorHorizontal,
  Settings,
  Share2,
  Square,
  SquareCode,
  SquareTerminal,
  Star,
  Strikethrough,
  Subscript,
  Superscript,
  Table2,
  Trash2,
  Underline,
  Upload,
  X,
} from 'lucide-vue-next'
import type { DesktopIconName } from './desktop-icon-names'

const props = withDefaults(defineProps<{
  name: DesktopIconName
  size?: number
  strokeWidth?: number
}>(), {
  size: 18,
  strokeWidth: 1.8,
})

const iconMap = {
  app: markRaw(LayoutGrid),
  command: markRaw(SquareTerminal),
  feedback: markRaw(MessageSquarePlus),
  home: markRaw(House),
  search: markRaw(Search),
  eye: markRaw(Eye),
  pin: markRaw(Pin),
  keyboard: markRaw(Keyboard),
  workspaces: markRaw(FolderOpen),
  primary: markRaw(Star),
  skills: markRaw(Puzzle),
  cron: markRaw(Clock3),
  runtime: markRaw(MonitorCog),
  cloud: markRaw(Cloud),
  'quick-open': markRaw(FolderSearch),
  settings: markRaw(Settings),
  plus: markRaw(Plus),
  refresh: markRaw(RefreshCw),
  handoff: markRaw(FolderOutput),
  download: markRaw(Download),
  share: markRaw(Share2),
  copy: markRaw(Copy),
  edit: markRaw(Pencil),
  quote: markRaw(Quote),
  trash: markRaw(Trash2),
  upload: markRaw(Upload),
  'upload-file': markRaw(FileUp),
  paperclip: markRaw(Paperclip),
  'sidebar-open': markRaw(PanelLeftOpen),
  'sidebar-close': markRaw(PanelLeftClose),
  'layout-single': markRaw(PanelTopOpen),
  'layout-split': markRaw(PanelsLeftBottom),
  'layout-browser': markRaw(LayoutPanelLeft),
  minus: markRaw(Minus),
  'fit-screen': markRaw(Scan),
  'rotate-left': markRaw(RotateCcw),
  'rotate-right': markRaw(RotateCw),
  'format-bold': markRaw(Bold),
  'format-underline': markRaw(Underline),
  'format-italic': markRaw(Italic),
  'format-strike': markRaw(Strikethrough),
  'format-heading': markRaw(Heading),
  'format-superscript': markRaw(Superscript),
  'format-subscript': markRaw(Subscript),
  'list-unordered': markRaw(List),
  'list-ordered': markRaw(ListOrdered),
  'list-task': markRaw(ListTodo),
  'code-inline': markRaw(Code),
  'code-block': markRaw(SquareCode),
  link: markRaw(Link),
  image: markRaw(Image),
  table: markRaw(Table2),
  divider: markRaw(SeparatorHorizontal),
  save: markRaw(Save),
  'save-file': markRaw(FilePenLine),
  maximize: markRaw(Square),
  close: markRaw(X),
} satisfies Record<DesktopIconName, unknown>

const iconComponent = computed(() => iconMap[props.name])
</script>

<template>
  <component
    :is="iconComponent"
    :size="size"
    :stroke-width="strokeWidth"
    :absolute-stroke-width="true"
    aria-hidden="true"
  />
</template>
