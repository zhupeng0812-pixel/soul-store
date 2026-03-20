<script setup lang="ts">
import Codemirror from 'codemirror-editor-vue3'
import 'codemirror/lib/codemirror.css'
import 'codemirror/addon/display/placeholder.js'
import 'codemirror/mode/javascript/javascript.js'
import 'codemirror/mode/markdown/markdown.js'
import 'codemirror/mode/python/python.js'
import 'codemirror/mode/css/css.js'
import 'codemirror/mode/htmlmixed/htmlmixed.js'
import 'codemirror/mode/xml/xml.js'
import 'codemirror/mode/yaml/yaml.js'
import 'codemirror/mode/shell/shell.js'
import 'codemirror/mode/sql/sql.js'
import 'codemirror/mode/vue/vue.js'
import 'codemirror/mode/clike/clike.js'
import 'codemirror/mode/go/go.js'
import 'codemirror/mode/rust/rust.js'
import 'codemirror/mode/toml/toml.js'
import 'codemirror/mode/properties/properties.js'
import { computed } from 'vue'
import type { Editor } from 'codemirror'

const props = defineProps<{
  modelValue: string
  filePath: string
  kind: string
  readonly?: boolean
  fillHeight?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'ready', editor: Editor): void
  (e: 'scroll', editor: Editor): void
  (e: 'save'): void
}>()

function modeForFile(filePath: string, kind: string) {
  if (kind === 'markdown') return 'markdown'
  if (kind === 'json') return 'application/json'
  if (kind === 'csv') return 'text/plain'

  const ext = filePath.split('.').pop()?.toLowerCase() || ''
  const mapping: Record<string, string> = {
    js: 'text/javascript',
    jsx: 'text/javascript',
    ts: 'text/typescript',
    tsx: 'text/typescript-jsx',
    py: 'text/x-python',
    html: 'text/html',
    htm: 'text/html',
    css: 'text/css',
    xml: 'application/xml',
    yaml: 'text/x-yaml',
    yml: 'text/x-yaml',
    sh: 'shell',
    sql: 'text/x-sql',
    vue: 'text/x-vue',
    java: 'text/x-java',
    go: 'text/x-go',
    rs: 'text/x-rustsrc',
    toml: 'text/x-toml',
    ini: 'text/x-properties',
  }
  return mapping[ext] || 'text/plain'
}

const options = computed(() => ({
  mode: modeForFile(props.filePath, props.kind),
  lineNumbers: true,
  lineWrapping: true,
  readOnly: props.readonly ? 'nocursor' : false,
  tabSize: 2,
  indentUnit: 2,
  viewportMargin: Infinity,
  styleActiveLine: true,
  extraKeys: {
    Tab: 'insertSoftTab',
    'Ctrl-S': () => emit('save'),
    'Cmd-S': () => emit('save'),
  },
}))

const editorHeight = computed(() => (props.fillHeight ? '100%' : 420))
</script>

<template>
  <Codemirror
    class="desktop-code-editor"
    :class="{ 'desktop-code-editor--fill': fillHeight }"
    :value="modelValue"
    :options="options"
    :height="editorHeight"
    placeholder="Start editing..."
    @change="(value: string) => emit('update:modelValue', value)"
    @ready="(editor: Editor) => emit('ready', editor)"
    @scroll="(editor: Editor) => emit('scroll', editor)"
  />
</template>

<style scoped>
:deep(.desktop-code-editor) {
  height: 420px;
}

:deep(.desktop-code-editor--fill) {
  height: 100%;
  min-height: 0;
}

:deep(.desktop-code-editor .codemirror-container) {
  border: none !important;
  box-shadow: none !important;
}

:deep(.CodeMirror) {
  min-height: 420px;
  height: 100%;
  font-size: 13px;
  line-height: 1.7;
  border-radius: 1rem;
  background: #fffdf9;
}

:deep(.desktop-code-editor--fill .CodeMirror) {
  min-height: 0;
}

:deep(.CodeMirror-scroll) {
  min-height: inherit;
}

:deep(.CodeMirror-gutters) {
  border-right: 1px solid rgba(36, 31, 28, 0.06);
  background: #f6f1ea;
}
</style>
