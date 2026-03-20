<script setup lang="ts">
import { Compartment, EditorState, type Extension } from '@codemirror/state'
import { EditorView, placeholder } from '@codemirror/view'
import {
  StreamLanguage,
  bracketMatching,
  defaultHighlightStyle,
  foldGutter,
  indentOnInput,
  syntaxHighlighting,
} from '@codemirror/language'
import {
  crosshairCursor,
  drawSelection,
  dropCursor,
  highlightActiveLine,
  highlightActiveLineGutter,
  highlightSpecialChars,
  keymap,
  lineNumbers,
  rectangularSelection,
} from '@codemirror/view'
import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands'
import { markdown } from '@codemirror/lang-markdown'
import { json } from '@codemirror/lang-json'
import { javascript } from '@codemirror/lang-javascript'
import { python } from '@codemirror/lang-python'
import { css } from '@codemirror/lang-css'
import { html } from '@codemirror/lang-html'
import { xml } from '@codemirror/lang-xml'
import { yaml } from '@codemirror/lang-yaml'
import { sql } from '@codemirror/lang-sql'
import { rust } from '@codemirror/lang-rust'
import { go } from '@codemirror/lang-go'
import { java as javaLanguage } from '@codemirror/lang-java'
import { shell as shellLanguage } from '@codemirror/legacy-modes/mode/shell'
import { toml as tomlLanguage } from '@codemirror/legacy-modes/mode/toml'
import { properties as propertiesLanguage } from '@codemirror/legacy-modes/mode/properties'
import { onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import {
  createCodeMirrorEditorController,
  type DesktopCodeEditorController,
} from '../editor/code-editor-controller'
import { markdownLivePreviewExtension } from '../editor/markdown-live-preview'

const props = defineProps<{
  modelValue: string
  filePath: string
  kind: string
  readonly?: boolean
  fillHeight?: boolean
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'ready', editor: DesktopCodeEditorController): void
  (e: 'scroll', editor: DesktopCodeEditorController): void
}>()

function languageForFile(filePath: string, kind: string): Extension {
  if (kind === 'markdown') return markdown()
  if (kind === 'json') return json()
  if (kind === 'csv') return []
  const ext = filePath.split('.').pop()?.toLowerCase() || ''
  switch (ext) {
    case 'js':
      return javascript()
    case 'jsx':
      return javascript({ jsx: true })
    case 'ts':
      return javascript({ typescript: true })
    case 'tsx':
      return javascript({ typescript: true, jsx: true })
    case 'py':
      return python()
    case 'html':
    case 'htm':
      return html()
    case 'css':
      return css()
    case 'xml':
      return xml()
    case 'yaml':
    case 'yml':
      return yaml()
    case 'sh':
      return StreamLanguage.define(shellLanguage)
    case 'sql':
      return sql()
    case 'vue':
      return html()
    case 'java':
      return javaLanguage()
    case 'go':
      return go()
    case 'rs':
      return rust()
    case 'toml':
      return StreamLanguage.define(tomlLanguage)
    case 'ini':
      return StreamLanguage.define(propertiesLanguage)
    default:
      return []
  }
}

function createReadOnlyExtension(readonly = false): Extension {
  return [
    EditorState.readOnly.of(Boolean(readonly)),
    EditorView.editable.of(!readonly),
  ]
}

function createMarkdownLivePreviewExtension(kind: string): Extension {
  return kind === 'markdown' ? markdownLivePreviewExtension() : []
}

const containerRef = ref<HTMLElement | null>(null)
const viewRef = shallowRef<EditorView | null>(null)
const controllerRef = shallowRef<DesktopCodeEditorController | null>(null)
const languageCompartment = new Compartment()
const readOnlyCompartment = new Compartment()
const markdownPreviewCompartment = new Compartment()
let detachScrollListener: (() => void) | null = null

const editorTheme = EditorView.theme({
  '&': {
    width: '100%',
    height: '100%',
    minHeight: '0',
    maxHeight: '100%',
    fontSize: '13px',
    lineHeight: '1.7',
    borderRadius: '0',
    backgroundColor: 'transparent',
    overflow: 'hidden',
  },
  '.cm-scroller': {
    width: '100%',
    height: '100%',
    minHeight: '0',
    minWidth: '100%',
    overflow: 'auto',
    overscrollBehavior: 'contain',
    fontFamily: 'inherit',
  },
  '.cm-sizer': {
    minWidth: '100%',
  },
  '.cm-content': {
    minHeight: '100%',
    boxSizing: 'border-box',
    padding: '10px 0 24px',
    caretColor: '#111827',
  },
  '.cm-line': {
    padding: '0 12px',
  },
  '.cm-gutters': {
    borderRight: '1px solid rgba(36, 31, 28, 0.06)',
    backgroundColor: '#f6f1ea',
  },
  '.cm-activeLineGutter': {
    backgroundColor: 'rgba(224, 233, 244, 0.72)',
  },
  '.cm-activeLine': {
    backgroundColor: 'rgba(224, 233, 244, 0.34)',
  },
  '.cm-placeholder': {
    color: 'rgba(87, 83, 78, 0.52)',
    fontStyle: 'italic',
  },
})

function emitScroll() {
  if (controllerRef.value) {
    emit('scroll', controllerRef.value)
  }
}

function syncDocument(value: string, resetSelection = false) {
  const view = viewRef.value
  if (!view) return

  const nextValue = String(value ?? '')
  const currentValue = view.state.doc.toString()
  if (currentValue === nextValue && !resetSelection) {
    return
  }

  const cursor = resetSelection ? 0 : Math.min(view.state.selection.main.head, nextValue.length)
  view.dispatch({
    changes: currentValue === nextValue ? undefined : { from: 0, to: currentValue.length, insert: nextValue },
    selection: { anchor: cursor },
  })
}

function destroyEditor() {
  detachScrollListener?.()
  detachScrollListener = null
  viewRef.value?.destroy()
  viewRef.value = null
  controllerRef.value = null
}

function createEditor() {
  const parent = containerRef.value
  if (!parent) return

  destroyEditor()

  const updateListener = EditorView.updateListener.of((update) => {
    if (update.docChanged) {
      emit('update:modelValue', update.state.doc.toString())
    }
    if (update.docChanged || update.geometryChanged) {
      emitScroll()
    }
  })

  const view = new EditorView({
    state: EditorState.create({
      doc: props.modelValue,
      extensions: [
        lineNumbers(),
        highlightSpecialChars(),
        history(),
        drawSelection(),
        dropCursor(),
        indentOnInput(),
        syntaxHighlighting(defaultHighlightStyle, { fallback: true }),
        bracketMatching(),
        foldGutter(),
        rectangularSelection(),
        crosshairCursor(),
        highlightActiveLine(),
        highlightActiveLineGutter(),
        keymap.of([...defaultKeymap, ...historyKeymap, indentWithTab]),
        EditorView.lineWrapping,
        placeholder('Start editing...'),
        languageCompartment.of(languageForFile(props.filePath, props.kind)),
        markdownPreviewCompartment.of(createMarkdownLivePreviewExtension(props.kind)),
        readOnlyCompartment.of(createReadOnlyExtension(props.readonly)),
        editorTheme,
        updateListener,
      ],
    }),
    parent,
  })

  const controller = createCodeMirrorEditorController(view)
  const handleScroll = () => {
    emit('scroll', controller)
  }

  view.scrollDOM.addEventListener('scroll', handleScroll, { passive: true })

  detachScrollListener = () => {
    view.scrollDOM.removeEventListener('scroll', handleScroll)
  }
  viewRef.value = view
  controllerRef.value = controller
  emit('ready', controller)
}

watch(
  () => props.modelValue,
  (value) => {
    syncDocument(value)
  },
)

watch(
  () => [props.filePath, props.kind] as const,
  () => {
    const view = viewRef.value
    if (!view) return
    view.dispatch({
      effects: [
        languageCompartment.reconfigure(languageForFile(props.filePath, props.kind)),
        markdownPreviewCompartment.reconfigure(createMarkdownLivePreviewExtension(props.kind)),
      ],
    })
    syncDocument(props.modelValue, true)
  },
)

watch(
  () => props.readonly,
  (readonly) => {
    const view = viewRef.value
    if (!view) return
    view.dispatch({
      effects: readOnlyCompartment.reconfigure(createReadOnlyExtension(readonly)),
    })
  },
)

onMounted(() => {
  createEditor()
})

onBeforeUnmount(() => {
  destroyEditor()
})
</script>

<template>
  <div
    class="desktop-code-editor"
    :class="{ 'desktop-code-editor--fill': fillHeight }"
  >
    <div ref="containerRef" class="desktop-code-editor__root" />
  </div>
</template>

<style scoped>
:deep(.desktop-code-editor) {
  width: 100%;
  height: 420px;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
}

:deep(.desktop-code-editor--fill) {
  width: 100%;
  height: 100%;
  min-height: 0;
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
}

:deep(.desktop-code-editor__root) {
  display: flex;
  width: 100%;
  height: 100%;
  min-height: 0;
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
  border: none !important;
  box-shadow: none !important;
}

:deep(.desktop-code-editor .cm-editor) {
  width: 100%;
  height: 100%;
  min-height: 0;
  min-width: 0;
  max-height: 100%;
  overflow: hidden;
}

:deep(.desktop-code-editor--fill .cm-editor) {
  min-height: 0;
}

:deep(.desktop-code-editor .cm-scroller) {
  width: 100%;
  height: 100%;
  min-height: 0;
  min-width: 0;
}

:deep(.desktop-code-editor .cm-focused) {
  outline: none;
}

:deep(.desktop-code-editor .cm-md-syntax-faded) {
  opacity: 0.34;
  color: rgba(87, 83, 78, 0.72);
}

:deep(.desktop-code-editor .cm-line.cm-md-live-heading-line-1),
:deep(.desktop-code-editor .cm-md-live-heading-1) {
  font-size: 1.7em;
  line-height: 1.35;
  font-weight: 760;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-heading-line-2),
:deep(.desktop-code-editor .cm-md-live-heading-2) {
  font-size: 1.45em;
  line-height: 1.4;
  font-weight: 720;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-heading-line-3),
:deep(.desktop-code-editor .cm-md-live-heading-3) {
  font-size: 1.24em;
  line-height: 1.45;
  font-weight: 690;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-heading-line-4),
:deep(.desktop-code-editor .cm-line.cm-md-live-heading-line-5),
:deep(.desktop-code-editor .cm-line.cm-md-live-heading-line-6),
:deep(.desktop-code-editor .cm-md-live-heading-4),
:deep(.desktop-code-editor .cm-md-live-heading-5),
:deep(.desktop-code-editor .cm-md-live-heading-6) {
  font-size: 1.08em;
  line-height: 1.55;
  font-weight: 650;
}

:deep(.desktop-code-editor .cm-md-live-strong) {
  font-weight: 720;
}

:deep(.desktop-code-editor .cm-md-live-emphasis) {
  font-style: italic;
}

:deep(.desktop-code-editor .cm-md-live-code) {
  border-radius: 6px;
  background: rgba(36, 31, 28, 0.07);
  padding: 0 4px;
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  font-size: 0.96em;
}

:deep(.desktop-code-editor .cm-md-live-strike) {
  text-decoration: line-through;
  opacity: 0.72;
}

:deep(.desktop-code-editor .cm-md-live-highlight) {
  border-radius: 5px;
  background: rgba(250, 204, 21, 0.24);
  box-shadow: inset 0 -1px 0 rgba(202, 138, 4, 0.18);
  padding: 0 2px;
}

:deep(.desktop-code-editor .cm-md-live-link) {
  color: #2563eb;
  text-decoration: underline;
  text-underline-offset: 2px;
}

:deep(.desktop-code-editor .cm-md-live-math) {
  color: #7c3aed;
  font-family: 'STIX Two Math', 'Cambria Math', 'Times New Roman', serif;
  font-style: italic;
}

:deep(.desktop-code-editor .cm-md-live-math--display) {
  display: inline-block;
  margin: 0 2px;
  padding: 0 6px;
  border-radius: 6px;
  background: rgba(124, 58, 237, 0.08);
}

:deep(.desktop-code-editor .cm-md-live-image-alt) {
  color: #1f2937;
  font-style: italic;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-list-line),
:deep(.desktop-code-editor .cm-line.cm-md-live-task-line),
:deep(.desktop-code-editor .cm-line.cm-md-live-quote-line),
:deep(.desktop-code-editor .cm-line.cm-md-live-callout-line),
:deep(.desktop-code-editor .cm-line.cm-md-live-reference-line) {
  position: relative;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-list-line),
:deep(.desktop-code-editor .cm-line.cm-md-live-task-line) {
  padding-left: calc(12px + (var(--md-list-depth, 0) * 16px));
}

:deep(.desktop-code-editor .cm-line.cm-md-live-quote-line),
:deep(.desktop-code-editor .cm-line.cm-md-live-callout-line) {
  padding-left: calc(12px + ((var(--md-quote-depth, 1) - 1) * 14px));
}

:deep(.desktop-code-editor .cm-md-live-prefix) {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 1.2rem;
  margin-right: 0.25rem;
  color: rgba(87, 83, 78, 0.86);
  user-select: none;
}

:deep(.desktop-code-editor .cm-md-live-bullet-prefix) {
  font-size: 1rem;
}

:deep(.desktop-code-editor .cm-md-live-order-prefix) {
  min-width: 1.5rem;
  font-size: 0.92em;
  font-variant-numeric: tabular-nums;
}

:deep(.desktop-code-editor .cm-md-live-task-prefix) {
  font-size: 0.98rem;
}

:deep(.desktop-code-editor .cm-md-live-task-prefix--checked) {
  color: #2563eb;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-task-line--checked) {
  color: rgba(87, 83, 78, 0.76);
  text-decoration: line-through;
  text-decoration-thickness: 1px;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-task-line--checked .cm-md-live-task-prefix) {
  text-decoration: none;
}

:deep(.desktop-code-editor .cm-md-live-quote-prefix) {
  color: rgba(37, 99, 235, 0.82);
  font-size: 1rem;
}

:deep(.desktop-code-editor .cm-md-live-image-prefix) {
  font-size: 0.95rem;
}

:deep(.desktop-code-editor .cm-md-live-frontmatter-prefix) {
  justify-content: flex-start;
  min-width: auto;
  padding: 0 8px;
  border-radius: 999px;
  background: rgba(36, 31, 28, 0.08);
  color: rgba(87, 83, 78, 0.9);
  font-size: 0.78rem;
  text-transform: uppercase;
  letter-spacing: 0.04em;
}

:deep(.desktop-code-editor .cm-md-live-wikilink-widget) {
  justify-content: flex-start;
  min-width: auto;
  padding: 0 4px;
  color: #1d4ed8;
  text-decoration: underline;
  text-underline-offset: 2px;
}

:deep(.desktop-code-editor .cm-md-live-embed-widget) {
  justify-content: flex-start;
  min-width: auto;
  padding: 0 8px;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.08);
  color: #1d4ed8;
  font-size: 0.84rem;
  text-transform: none;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-callout-line) {
  background: rgba(250, 245, 223, 0.72);
  border-left: 3px solid rgba(217, 119, 6, 0.35);
  border-radius: 10px;
  color: #7c4a03;
  font-weight: 600;
  box-shadow: inset 0 0 0 1px rgba(217, 119, 6, 0.08);
}

:deep(.desktop-code-editor .cm-md-live-callout-prefix) {
  justify-content: flex-start;
  min-width: auto;
  padding: 0 8px;
  border-radius: 999px;
  background: rgba(217, 119, 6, 0.12);
  color: #92400e;
  font-size: 0.82rem;
  text-transform: capitalize;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-reference-line) {
  color: rgba(87, 83, 78, 0.72);
}

:deep(.desktop-code-editor .cm-line.cm-md-live-frontmatter-fence) {
  min-height: 8px;
  color: transparent;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-frontmatter-body) {
  color: rgba(87, 83, 78, 0.78);
  background: rgba(36, 31, 28, 0.04);
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
}

:deep(.desktop-code-editor .cm-md-live-reference-prefix) {
  justify-content: flex-start;
  min-width: auto;
  padding: 0 6px;
  border-radius: 999px;
  background: rgba(36, 31, 28, 0.06);
  color: rgba(87, 83, 78, 0.88);
  font-size: 0.78rem;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-code-block-line) {
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
  font-size: 0.95em;
  line-height: 1.75;
  color: #1f2937;
  background: rgba(36, 31, 28, 0.05);
  border-left: 3px solid rgba(59, 130, 246, 0.22);
  padding-left: 14px;
  padding-right: 14px;
}

:deep(.desktop-code-editor .cm-md-live-code-keyword) {
  color: #7c3aed;
  font-weight: 650;
}

:deep(.desktop-code-editor .cm-md-live-code-string) {
  color: #0f766e;
}

:deep(.desktop-code-editor .cm-md-live-code-number) {
  color: #b45309;
}

:deep(.desktop-code-editor .cm-md-live-code-comment) {
  color: rgba(87, 83, 78, 0.66);
  font-style: italic;
}

:deep(.desktop-code-editor .cm-md-live-code-function) {
  color: #1d4ed8;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-code-block-line--first) {
  border-top-left-radius: 10px;
  border-top-right-radius: 10px;
  padding-top: 8px;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-code-block-line--last) {
  border-bottom-left-radius: 10px;
  border-bottom-right-radius: 10px;
  padding-bottom: 8px;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-code-block-fence) {
  min-height: 12px;
  background: rgba(36, 31, 28, 0.05);
  border-left: 3px solid rgba(59, 130, 246, 0.22);
  color: transparent;
  padding-left: 14px;
  padding-right: 14px;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-code-block-fence--start) {
  border-top-left-radius: 10px;
  border-top-right-radius: 10px;
  padding-top: 8px;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-code-block-fence--end) {
  border-bottom-left-radius: 10px;
  border-bottom-right-radius: 10px;
  min-height: 8px;
  padding-bottom: 8px;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-code-block-fence--start::after) {
  content: attr(data-code-language);
  display: inline-flex;
  align-items: center;
  border-radius: 999px;
  background: rgba(37, 99, 235, 0.1);
  color: #1d4ed8;
  padding: 2px 8px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.01em;
  text-transform: lowercase;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-code-block-fence--start:not(.cm-md-live-code-block-fence--named)::after) {
  content: 'code';
}

:deep(.desktop-code-editor .cm-line.cm-md-live-table-line) {
  background: rgba(255, 255, 255, 0.82);
  border-left: 1px solid rgba(36, 31, 28, 0.08);
  border-right: 1px solid rgba(36, 31, 28, 0.08);
  padding-left: 10px;
  padding-right: 10px;
  font-variant-numeric: tabular-nums;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-table-line--header) {
  background: rgba(224, 233, 244, 0.42);
  border-top: 1px solid rgba(36, 31, 28, 0.08);
  border-top-left-radius: 10px;
  border-top-right-radius: 10px;
  font-weight: 650;
  color: #1f2937;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-table-line--body:last-of-type) {
  border-bottom-left-radius: 10px;
  border-bottom-right-radius: 10px;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-table-line--separator) {
  min-height: 2px;
  background: rgba(36, 31, 28, 0.12);
  border-left: 1px solid rgba(36, 31, 28, 0.08);
  border-right: 1px solid rgba(36, 31, 28, 0.08);
  padding-top: 0;
  padding-bottom: 0;
}

:deep(.desktop-code-editor .cm-md-live-table-divider) {
  display: inline-flex;
  width: 1px;
  align-self: stretch;
  height: 1.2em;
  margin: 0 8px;
  background: rgba(36, 31, 28, 0.12);
  vertical-align: middle;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-hr-line) {
  min-height: 18px;
  position: relative;
}

:deep(.desktop-code-editor .cm-line.cm-md-live-hr-line::after) {
  content: '';
  position: absolute;
  left: 12px;
  right: 12px;
  top: 50%;
  height: 1px;
  background: rgba(36, 31, 28, 0.16);
  transform: translateY(-50%);
}

:deep(.desktop-code-editor .cm-line.cm-md-live-setext-underline) {
  min-height: 4px;
  line-height: 0.2;
  padding-top: 0;
  padding-bottom: 0;
}
</style>
