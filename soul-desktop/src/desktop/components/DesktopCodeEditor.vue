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

const containerRef = ref<HTMLElement | null>(null)
const viewRef = shallowRef<EditorView | null>(null)
const controllerRef = shallowRef<DesktopCodeEditorController | null>(null)
const languageCompartment = new Compartment()
const readOnlyCompartment = new Compartment()
let detachScrollListener: (() => void) | null = null

const editorTheme = EditorView.theme({
  '&': {
    height: '100%',
    minHeight: '0',
    maxHeight: '100%',
    fontSize: '13px',
    lineHeight: '1.7',
    borderRadius: '1rem',
    backgroundColor: '#fffdf9',
    overflow: 'hidden',
  },
  '.cm-scroller': {
    height: '100%',
    minHeight: '0',
    overflow: 'auto',
    overscrollBehavior: 'contain',
    fontFamily: 'inherit',
  },
  '.cm-content': {
    minHeight: '100%',
    boxSizing: 'border-box',
    padding: '8px 0',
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
      effects: languageCompartment.reconfigure(languageForFile(props.filePath, props.kind)),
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
  height: 420px;
  min-height: 0;
  overflow: hidden;
}

:deep(.desktop-code-editor--fill) {
  height: 100%;
  min-height: 0;
  overflow: hidden;
}

:deep(.desktop-code-editor__root) {
  display: flex;
  height: 100%;
  min-height: inherit;
  min-width: 0;
  overflow: hidden;
  border: none !important;
  box-shadow: none !important;
}

:deep(.desktop-code-editor .cm-editor) {
  width: 100%;
  height: 100%;
  min-height: 0;
  max-height: 100%;
  overflow: hidden;
}

:deep(.desktop-code-editor--fill .cm-editor) {
  min-height: 0;
}

:deep(.desktop-code-editor .cm-scroller) {
  height: 100%;
  min-height: 0;
}

:deep(.desktop-code-editor .cm-focused) {
  outline: none;
}
</style>
