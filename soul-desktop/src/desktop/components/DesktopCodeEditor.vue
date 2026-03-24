<script setup lang="ts">
import { Compartment, EditorState, type Extension } from '@codemirror/state'
import { EditorView, placeholder } from '@codemirror/view'
import {
  StreamLanguage,
  HighlightStyle,
  bracketMatching,
  defaultHighlightStyle,
  foldGutter,
  indentOnInput,
  syntaxHighlighting,
} from '@codemirror/language'
import { tags } from '@lezer/highlight'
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
import { defaultKeymap, history, historyKeymap, indentWithTab, redo, undo } from '@codemirror/commands'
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
import { computed, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { useMessage } from 'naive-ui'
import {
  createCodeMirrorEditorController,
  type DesktopCodeEditorController,
} from '../editor/code-editor-controller'
import { markdownLivePreviewExtension, resolveMarkdownLinkAtPosition } from '../editor/markdown-live-preview'
import { desktopApi } from '../api/desktop'
import { normalizeSafeExternalUrl } from '../../../shared/external-links.mjs'
import { inferTextLanguageId } from '../../../shared/file-language.mjs'
import DesktopIcon from './DesktopIcon.vue'
import type { DesktopIconName } from './desktop-icon-names'

type DesktopMarkdownPastedImage = {
  markdownTarget: string
  altText?: string | null
}

type DesktopMarkdownPasteImagePayload = {
  sourcePath: string
  sourceName: string
  filePath: string
}

type DesktopCodeEditorQuoteSelection = {
  text: string
  lineStart: number | null
  lineEnd: number | null
  columnStart: number | null
  columnEnd: number | null
}

const props = defineProps<{
  modelValue: string
  filePath: string
  kind: string
  readonly?: boolean
  fillHeight?: boolean
  pasteImageHandler?: ((payload: DesktopMarkdownPasteImagePayload) => Promise<DesktopMarkdownPastedImage | null>) | null
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void
  (e: 'ready', editor: DesktopCodeEditorController): void
  (e: 'scroll', editor: DesktopCodeEditorController): void
  (e: 'open-link', target: string): void
  (e: 'request-save'): void
  (e: 'quote-selection', payload: DesktopCodeEditorQuoteSelection): void
}>()

const message = useMessage()

function languageForFile(filePath: string, kind: string): Extension {
  switch (inferTextLanguageId(filePath, kind)) {
    case 'markdown':
      return markdown()
    case 'json':
      return json()
    case 'csv':
      return []
    case 'javascript':
      return javascript()
    case 'jsx':
      return javascript({ jsx: true })
    case 'typescript':
      return javascript({ typescript: true })
    case 'tsx':
      return javascript({ typescript: true, jsx: true })
    case 'python':
      return python()
    case 'html':
      return html()
    case 'css':
      return css()
    case 'xml':
      return xml()
    case 'yaml':
      return yaml()
    case 'shell':
      return StreamLanguage.define(shellLanguage)
    case 'sql':
      return sql()
    case 'vue':
      return html()
    case 'java':
      return javaLanguage()
    case 'go':
      return go()
    case 'rust':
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
  return kind === 'markdown'
    ? [
        markdownLivePreviewExtension(),
        EditorView.editorAttributes.of({
          class: 'cm-markdown-live-preview-editor',
        }),
      ]
    : []
}

function createMarkdownInteractionExtension(kind: string): Extension {
  if (kind !== 'markdown') return []

  const resolveLinkTargetFromEvent = (event: MouseEvent, view: EditorView) => {
    if (!event.metaKey && !event.ctrlKey) return null

    const domTarget = event.target
    const targetElement =
      domTarget instanceof HTMLElement
        ? domTarget
        : domTarget instanceof Node
          ? domTarget.parentElement
          : null
    if (!targetElement?.closest('.cm-md-live-link, .cm-md-live-wikilink-widget, .cm-md-live-embed-widget')) {
      return null
    }

    const attrTarget = targetElement.closest<HTMLElement>('[data-md-link-target]')?.getAttribute('data-md-link-target')
    let resolvedTarget = attrTarget?.trim() || ''

    if (!resolvedTarget) {
      let position: number | null = null
      if (domTarget instanceof Node) {
        try {
          position = view.posAtDOM(domTarget, 0)
        } catch {
          position = null
        }
      }
      if (position == null) {
        position = view.posAtCoords({ x: event.clientX, y: event.clientY })
      }
      if (position == null) return null
      const resolvedLink = resolveMarkdownLinkAtPosition(view, position)
      if (!resolvedLink) return null
      resolvedTarget = resolvedLink.target
    }

    return resolvedTarget || null
  }

  return EditorView.domEventHandlers({
    mousedown(event, view) {
      const resolvedTarget = resolveLinkTargetFromEvent(event, view)
      if (!resolvedTarget) return false
      event.preventDefault()
      event.stopPropagation()
      return true
    },
    paste(event) {
      if (props.readonly || !props.pasteImageHandler) return false
      if (!clipboardIncludesImageData(event)) return false
      event.preventDefault()
      void handleMarkdownImagePaste()
      return true
    },
    click(event, view) {
      const resolvedTarget = resolveLinkTargetFromEvent(event, view)
      if (!resolvedTarget) return false

      const targetUrl = normalizeSafeExternalUrl(resolvedTarget, window.location.href)
      if (!targetUrl) {
        event.preventDefault()
        event.stopPropagation()
        emit('open-link', resolvedTarget)
        return true
      }

      event.preventDefault()
      event.stopPropagation()
      void desktopApi.app.openExternal(targetUrl)
      return true
    },
  })
}

function createQuoteSelectionExtension(): Extension {
  return EditorView.domEventHandlers({
    contextmenu(event, view) {
      return openQuoteMenu(event, view)
    },
  })
}

const containerRef = ref<HTMLElement | null>(null)
const contextMenuRef = ref<HTMLElement | null>(null)
const viewRef = shallowRef<EditorView | null>(null)
const controllerRef = shallowRef<DesktopCodeEditorController | null>(null)
const languageCompartment = new Compartment()
const readOnlyCompartment = new Compartment()
const markdownPreviewCompartment = new Compartment()
const markdownInteractionCompartment = new Compartment()
let detachScrollListener: (() => void) | null = null
let detachContextMenuDismiss: (() => void) | null = null
const pastingImage = ref(false)
const quoteMenuVisible = ref(false)
const quoteMenuX = ref(0)
const quoteMenuY = ref(0)
const quoteSelection = ref<DesktopCodeEditorQuoteSelection | null>(null)
const markdownHeadingHighlightOverride = HighlightStyle.define([
  {
    tag: [
      tags.heading,
      tags.heading1,
      tags.heading2,
      tags.heading3,
      tags.heading4,
      tags.heading5,
      tags.heading6,
    ],
    textDecoration: 'none',
    color: 'inherit',
    fontWeight: 'inherit',
  },
])
const codeSyntaxHighlightStyle = HighlightStyle.define([
  {
    tag: [tags.keyword, tags.modifier, tags.controlKeyword, tags.operatorKeyword],
    color: '#8b5cf6',
    fontWeight: '600',
  },
  {
    tag: [tags.string, tags.special(tags.string), tags.regexp, tags.escape],
    color: '#0f766e',
  },
  {
    tag: [tags.number, tags.integer, tags.float, tags.bool, tags.null, tags.atom],
    color: '#b45309',
  },
  {
    tag: [tags.comment, tags.lineComment, tags.blockComment, tags.docComment],
    color: 'rgba(100, 116, 139, 0.92)',
    fontStyle: 'italic',
  },
  {
    tag: [tags.propertyName, tags.attributeName],
    color: '#1d4ed8',
  },
  {
    tag: [tags.variableName, tags.definition(tags.variableName), tags.labelName],
    color: '#0f172a',
  },
  {
    tag: [tags.typeName, tags.className, tags.namespace],
    color: '#be185d',
  },
  {
    tag: [tags.tagName],
    color: '#c2410c',
  },
  {
    tag: [tags.angleBracket, tags.bracket, tags.paren, tags.squareBracket, tags.punctuation],
    color: 'rgba(71, 85, 105, 0.9)',
  },
  {
    tag: [tags.meta],
    color: '#7c3aed',
  },
])
const isMarkdownToolbarEnabled = computed(() => props.kind === 'markdown' && !props.readonly)

type MarkdownToolbarAction = {
  key: string
  icon: DesktopIconName
  title: string
  run: () => void
}

const editorTheme = EditorView.theme({
  '&': {
    display: 'flex',
    flexDirection: 'column',
    width: '100%',
    height: '100%',
    minHeight: '0',
    maxHeight: '100%',
    fontSize: '14px',
    lineHeight: '1.78',
    borderRadius: '0',
    backgroundColor: 'transparent',
    overflow: 'hidden',
  },
  '.cm-scroller': {
    flex: '1 1 auto',
    width: '100%',
    height: 'auto',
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
    minHeight: 'auto',
    boxSizing: 'border-box',
    padding: '14px 0 32px',
    caretColor: 'var(--desktop-text)',
  },
  '.cm-line': {
    padding: '0 18px',
  },
  '.cm-gutters': {
    borderRight: '1px solid var(--desktop-border)',
    backgroundColor: 'var(--desktop-panel-strong)',
    minHeight: '100%',
  },
  '.cm-gutterElement': {
    color: 'var(--desktop-soft)',
    backgroundColor: 'var(--desktop-panel-strong)',
  },
  '.cm-activeLineGutter': {
    color: 'var(--desktop-text)',
    backgroundColor: 'color-mix(in srgb, var(--desktop-highlight) 24%, var(--desktop-panel-strong))',
  },
  '.cm-activeLine': {
    backgroundColor: 'color-mix(in srgb, var(--desktop-highlight) 16%, transparent)',
  },
  '.cm-placeholder': {
    color: 'var(--desktop-soft)',
    fontStyle: 'italic',
  },
})

const markdownLivePreviewTheme = EditorView.baseTheme({
  '&.cm-markdown-live-preview-editor .cm-content': {
    width: '100%',
  },
  '&.cm-markdown-live-preview-editor .cm-line': {
    maxWidth: '100%',
  },
  '&.cm-markdown-live-preview-editor .cm-activeLine': {
    backgroundColor: 'color-mix(in srgb, var(--desktop-highlight) 10%, transparent)',
  },
  '& .cm-md-live-heading-1, & .cm-line.cm-md-live-heading-line-1': {
    fontSize: '2.8rem',
    lineHeight: '1.08',
    fontWeight: '760',
    letterSpacing: '-0.035em',
    color: 'var(--desktop-text)',
    paddingTop: '10px',
    paddingBottom: '18px',
    boxShadow: 'none',
    textDecoration: 'none',
  },
  '& .cm-md-live-heading-2, & .cm-line.cm-md-live-heading-line-2': {
    fontSize: '2.15rem',
    lineHeight: '1.14',
    fontWeight: '730',
    letterSpacing: '-0.03em',
    color: 'var(--desktop-text)',
    paddingTop: '30px',
    paddingBottom: '15px',
    boxShadow: 'none',
    textDecoration: 'none',
  },
  '& .cm-md-live-heading-3, & .cm-line.cm-md-live-heading-line-3': {
    fontSize: '1.58rem',
    lineHeight: '1.18',
    fontWeight: '700',
    letterSpacing: '-0.018em',
    color: 'var(--desktop-text)',
    paddingTop: '22px',
    paddingBottom: '10px',
    textDecoration: 'none',
  },
  '& .cm-md-live-heading-4, & .cm-line.cm-md-live-heading-line-4': {
    fontSize: '1.18rem',
    lineHeight: '1.3',
    fontWeight: '680',
    color: 'var(--desktop-text)',
    paddingTop: '18px',
    paddingBottom: '8px',
    textDecoration: 'none',
  },
  '& .cm-md-live-heading-5, & .cm-md-live-heading-6, & .cm-line.cm-md-live-heading-line-5, & .cm-line.cm-md-live-heading-line-6': {
    fontSize: '0.95rem',
    lineHeight: '1.45',
    fontWeight: '680',
    color: 'var(--desktop-text)',
    paddingTop: '16px',
    paddingBottom: '6px',
    textDecoration: 'none',
  },
  '& .cm-line.cm-md-live-paragraph-line': {
    color: 'var(--desktop-text)',
    lineHeight: '1.72',
  },
  '& .cm-line.cm-md-live-paragraph-line--last': {
    paddingBottom: '14px',
  },
  '& .cm-line.cm-md-live-list-line, & .cm-line.cm-md-live-task-line': {
    paddingLeft: 'calc(18px + (var(--md-list-depth, 0) * 22px))',
    paddingTop: '0',
    paddingBottom: '0',
    lineHeight: '1.72',
  },
  '& .cm-line.cm-md-live-list-line--first, & .cm-line.cm-md-live-task-line--first': {
    paddingTop: '6px',
  },
  '& .cm-line.cm-md-live-list-line--last, & .cm-line.cm-md-live-task-line--last': {
    paddingBottom: '10px',
  },
  '& .cm-line.cm-md-live-quote-line': {
    paddingLeft: 'calc(18px + 14px + ((var(--md-quote-depth, 1) - 1) * 14px))',
    paddingTop: '5px',
    paddingBottom: '5px',
    lineHeight: '1.72',
    borderLeft: '3px solid var(--desktop-brand)',
    background: 'color-mix(in srgb, var(--desktop-brand-soft) 36%, var(--desktop-panel-strong))',
    color: 'var(--desktop-muted)',
    boxShadow: 'none',
  },
  '& .cm-line.cm-md-live-quote-line--last': {
    borderBottomRightRadius: '10px',
    paddingBottom: '12px',
  },
  '& .cm-md-live-prefix': {
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    minWidth: '1.2rem',
    marginRight: '0.4rem',
    color: 'var(--desktop-muted)',
    userSelect: 'none',
  },
  '& .cm-md-live-bullet-prefix': {
    minWidth: '1rem',
    justifyContent: 'center',
    fontSize: '0.9rem',
    color: 'color-mix(in srgb, var(--desktop-text) 62%, var(--desktop-muted))',
  },
  '& .cm-md-live-order-prefix': {
    minWidth: '1.9rem',
    justifyContent: 'flex-end',
    fontSize: '0.94em',
    fontWeight: '600',
    fontVariantNumeric: 'tabular-nums',
    color: 'var(--desktop-muted)',
    paddingRight: '0.1rem',
  },
  '& .cm-md-live-task-prefix--checked': {
    color: 'var(--desktop-brand-strong)',
  },
  '& .cm-line.cm-md-live-task-line--checked': {
    color: 'var(--desktop-muted)',
    textDecoration: 'line-through',
    textDecorationThickness: '1px',
    textDecorationColor: 'color-mix(in srgb, var(--desktop-muted) 68%, transparent)',
  },
  '& .cm-line.cm-md-live-task-line--checked .cm-md-live-task-prefix': {
    textDecoration: 'none',
  },
  '& .cm-md-live-link': {
    color: 'var(--desktop-brand-strong)',
    textDecoration: 'underline',
    textDecorationThickness: '1px',
    textUnderlineOffset: '2px',
    textDecorationColor: 'color-mix(in srgb, var(--desktop-brand-strong) 72%, transparent)',
    borderRadius: '4px',
    transition: 'color 120ms ease, background-color 120ms ease, text-decoration-color 120ms ease',
    cursor: 'pointer',
  },
  '& .cm-md-live-link:hover': {
    color: 'var(--desktop-brand)',
    background: 'color-mix(in srgb, var(--desktop-brand-soft) 18%, transparent)',
    textDecorationColor: 'currentColor',
  },
  '& .cm-md-live-code': {
    borderRadius: '6px',
    border: '0',
    background: 'color-mix(in srgb, var(--desktop-border) 70%, transparent)',
    color: 'var(--desktop-text)',
    boxShadow: 'none',
    padding: '0.14em 0.42em',
    fontFamily: "'SFMono-Regular', 'Cascadia Code', 'JetBrains Mono', Consolas, 'Liberation Mono', Menlo, monospace",
    fontSize: '0.88em',
    lineHeight: '1.357em',
  },
  '& .cm-md-live-strong': {
    fontWeight: '720',
    color: 'var(--desktop-text)',
  },
  '& .cm-md-live-emphasis': {
    fontStyle: 'italic',
  },
  '& .cm-md-live-highlight': {
    borderRadius: '5px',
    background: 'rgba(250, 204, 21, 0.22)',
    boxShadow: 'inset 0 -1px 0 rgba(202, 138, 4, 0.16)',
    padding: '0.04em 0.22em',
  },
  '& .cm-md-syntax-faded': {
    opacity: '0.34',
    color: 'rgba(87, 83, 78, 0.72)',
  },
  '& .cm-md-live-strike': {
    textDecoration: 'line-through',
    opacity: '0.8',
  },
  '& .cm-md-live-math': {
    color: '#7c3aed',
    fontFamily: "'STIX Two Math', 'Cambria Math', 'Times New Roman', serif",
    fontStyle: 'italic',
  },
  '& .cm-md-live-math--display': {
    display: 'inline-block',
    margin: '0 2px',
    padding: '0 6px',
    borderRadius: '6px',
    background: 'rgba(124, 58, 237, 0.08)',
  },
  '& .cm-md-live-image-alt': {
    color: 'var(--desktop-text)',
    fontStyle: 'italic',
  },
  '& .cm-line.cm-md-live-paragraph-line--first': {
    paddingTop: '0',
  },
  '& .cm-line.cm-md-live-list-line, & .cm-line.cm-md-live-task-line, & .cm-line.cm-md-live-quote-line, & .cm-line.cm-md-live-callout-line, & .cm-line.cm-md-live-reference-line, & .cm-line.cm-md-live-paragraph-line, & .cm-line.cm-md-live-frontmatter-body, & .cm-line.cm-md-live-code-block-line, & .cm-line.cm-md-live-code-block-fence, & .cm-line.cm-md-live-table-line, & .cm-line.cm-md-live-hr-line': {
    position: 'relative',
    width: '100%',
    boxSizing: 'border-box',
  },
  '& .cm-md-live-task-prefix': {
    fontSize: '0.98rem',
  },
  '& .cm-line.cm-md-live-quote-line--first': {
    borderTopRightRadius: '10px',
    paddingTop: '10px',
  },
  '& .cm-md-live-quote-prefix': {
    color: 'var(--desktop-brand)',
    fontSize: '1rem',
  },
  '& .cm-md-live-image-prefix': {
    fontSize: '0.95rem',
  },
  '& .cm-md-live-frontmatter-prefix': {
    justifyContent: 'flex-start',
    minWidth: 'auto',
    padding: '0',
    color: 'var(--desktop-soft)',
    fontSize: '0.7rem',
    textTransform: 'uppercase',
    letterSpacing: '0.04em',
  },
  '& .cm-md-live-wikilink-widget': {
    justifyContent: 'flex-start',
    minWidth: 'auto',
    padding: '0 2px',
    color: 'var(--desktop-brand-strong)',
    textDecoration: 'underline',
    textUnderlineOffset: '2px',
    cursor: 'pointer',
  },
  '& .cm-md-live-embed-widget': {
    justifyContent: 'flex-start',
    minWidth: 'auto',
    padding: '0.08em 0.5em',
    borderRadius: 'var(--md-live-inline-radius)',
    background: 'color-mix(in srgb, var(--desktop-border) 72%, white 28%)',
    color: 'var(--desktop-brand-strong)',
    fontSize: '0.84rem',
    textTransform: 'none',
    cursor: 'pointer',
  },
  '& .cm-line.cm-md-live-callout-line': {
    paddingLeft: 'calc(18px + 14px + ((var(--md-quote-depth, 1) - 1) * 14px))',
    paddingTop: '7px',
    paddingBottom: '7px',
    lineHeight: '1.72',
    background: 'color-mix(in srgb, var(--desktop-brand-soft) 20%, var(--desktop-panel-strong))',
    borderLeft: '3px solid var(--desktop-brand)',
    color: 'var(--desktop-text)',
    boxShadow: 'none',
  },
  '& .cm-line.cm-md-live-callout-line--first': {
    borderTopRightRadius: 'var(--md-live-block-radius)',
    paddingTop: '10px',
  },
  '& .cm-line.cm-md-live-callout-line--last': {
    borderBottomRightRadius: 'var(--md-live-block-radius)',
    paddingBottom: '10px',
  },
  '& .cm-line.cm-md-live-callout-line--header': {
    fontWeight: '720',
  },
  '& .cm-line.cm-md-live-callout-line--body': {
    paddingTop: '4px',
    paddingBottom: '5px',
    fontWeight: '470',
    lineHeight: '1.72',
    color: 'color-mix(in srgb, var(--desktop-text) 90%, var(--desktop-muted))',
  },
  '& .cm-md-live-callout-prefix': {
    justifyContent: 'flex-start',
    minWidth: 'auto',
    padding: '0',
    color: 'var(--desktop-brand-strong)',
    fontSize: '0.74rem',
    letterSpacing: '0.04em',
    fontWeight: '700',
    textTransform: 'capitalize',
  },
  '& .cm-line.cm-md-live-reference-line': {
    color: 'var(--desktop-muted)',
    paddingTop: '3px',
    paddingBottom: '3px',
  },
  '& .cm-line.cm-md-live-frontmatter-fence': {
    minHeight: '10px',
    color: 'transparent',
    background: 'color-mix(in srgb, var(--desktop-border) 28%, transparent)',
  },
  '& .cm-line.cm-md-live-frontmatter-body': {
    color: 'var(--desktop-muted)',
    background: 'color-mix(in srgb, var(--desktop-border) 36%, transparent)',
    borderLeft: '2px solid var(--desktop-border-strong)',
    fontFamily: "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace",
    paddingTop: '3px',
    paddingBottom: '3px',
  },
  '& .cm-md-live-reference-prefix': {
    justifyContent: 'flex-start',
    minWidth: 'auto',
    padding: '0',
    color: 'var(--desktop-soft)',
    fontSize: '0.72rem',
    textTransform: 'uppercase',
    letterSpacing: '0.04em',
  },
  '& .cm-line.cm-md-live-code-block-line': {
    fontFamily: "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace",
    fontSize: '0.9em',
    lineHeight: '1.62',
    color: '#d4d4d4',
    background: '#1e1e1e',
    boxShadow: 'inset 1px 0 0 rgba(255, 255, 255, 0.035), inset -1px 0 0 rgba(255, 255, 255, 0.035)',
    paddingLeft: '14px',
    paddingRight: '14px',
    whiteSpace: 'pre-wrap',
  },
  '& .cm-md-live-code-keyword': {
    color: '#569cd6',
    fontWeight: '650',
  },
  '& .cm-md-live-code-string': {
    color: '#ce9178',
  },
  '& .cm-md-live-code-number': {
    color: '#b5cea8',
  },
  '& .cm-md-live-code-comment': {
    color: '#6a9955',
    fontStyle: 'italic',
  },
  '& .cm-md-live-code-function': {
    color: '#dcdcaa',
  },
  '& .cm-line.cm-md-live-code-block-line--first': {
    borderTopLeftRadius: '0',
    borderTopRightRadius: '0',
    paddingTop: '0',
  },
  '& .cm-line.cm-md-live-code-block-line--last': {
    borderBottomLeftRadius: '0',
    borderBottomRightRadius: '0',
    paddingBottom: '0',
  },
  '& .cm-line.cm-md-live-code-block-fence': {
    minHeight: '12px',
    background: '#1e1e1e',
    color: 'transparent',
    boxShadow: 'inset 1px 0 0 rgba(255, 255, 255, 0.035), inset -1px 0 0 rgba(255, 255, 255, 0.035)',
    paddingLeft: '14px',
    paddingRight: '14px',
  },
  '& .cm-line.cm-md-live-code-block-fence--start': {
    borderTopLeftRadius: 'var(--md-live-block-radius)',
    borderTopRightRadius: 'var(--md-live-block-radius)',
    paddingTop: '10px',
  },
  '& .cm-line.cm-md-live-code-block-fence--end': {
    borderBottomLeftRadius: 'var(--md-live-block-radius)',
    borderBottomRightRadius: 'var(--md-live-block-radius)',
    minHeight: '8px',
    paddingBottom: '10px',
  },
  '& .cm-line.cm-md-live-code-block-fence--start::after': {
    content: 'attr(data-code-language)',
    display: 'inline-flex',
    alignItems: 'center',
    borderRadius: '999px',
    background: 'rgba(255, 255, 255, 0.075)',
    color: '#98c6f3',
    padding: '2px 7px',
    fontSize: '11px',
    fontWeight: '600',
    letterSpacing: '0.01em',
    textTransform: 'lowercase',
    boxShadow: 'inset 0 0 0 1px rgba(255, 255, 255, 0.04)',
  },
  '& .cm-line.cm-md-live-code-block-fence--start:not(.cm-md-live-code-block-fence--named)::after': {
    content: '"code"',
  },
  '& .cm-line.cm-md-live-table-line': {
    display: 'block',
    background: 'color-mix(in srgb, var(--desktop-panel-strong) 94%, transparent)',
    borderLeft: '1px solid var(--desktop-border)',
    borderRight: '1px solid var(--desktop-border)',
    color: 'var(--desktop-text)',
    paddingLeft: '12px',
    paddingRight: '12px',
    paddingTop: '8px',
    paddingBottom: '8px',
    lineHeight: '1.68',
    fontVariantNumeric: 'tabular-nums',
  },
  '& .cm-line.cm-md-live-table-line--header': {
    background: 'color-mix(in srgb, var(--desktop-border) 42%, transparent)',
    borderTop: '1px solid var(--desktop-border)',
    borderTopLeftRadius: 'var(--md-live-block-radius)',
    borderTopRightRadius: 'var(--md-live-block-radius)',
    fontWeight: '650',
    color: 'var(--desktop-text)',
    boxShadow: 'inset 0 -1px 0 var(--desktop-border)',
    letterSpacing: '0.01em',
  },
  '& .cm-line.cm-md-live-table-line--body': {
    boxShadow: 'inset 0 -1px 0 var(--desktop-border)',
  },
  '& .cm-line.cm-md-live-table-line--body-last': {
    borderBottomLeftRadius: 'var(--md-live-block-radius)',
    borderBottomRightRadius: 'var(--md-live-block-radius)',
    boxShadow: 'none',
  },
  '& .cm-line.cm-md-live-table-line--separator': {
    minHeight: '1px',
    background: 'var(--desktop-border)',
    borderLeft: '1px solid var(--desktop-border)',
    borderRight: '1px solid var(--desktop-border)',
    paddingTop: '0',
    paddingBottom: '0',
  },
  '& .cm-md-live-table-row-content': {
    display: 'grid',
    width: '100%',
    alignItems: 'start',
    columnGap: '0',
    boxSizing: 'border-box',
  },
  '& .cm-md-live-table-cell': {
    minWidth: '0',
    overflowWrap: 'anywhere',
    wordBreak: 'break-word',
    lineHeight: '1.65',
    paddingRight: '4px',
    color: 'var(--desktop-text)',
  },
  '& .cm-md-live-table-cell + .cm-md-live-table-cell': {
    borderLeft: '1px solid var(--desktop-border)',
    paddingLeft: '12px',
    marginLeft: '0',
  },
  '& .cm-md-live-table-cell--header': {
    fontWeight: '680',
    letterSpacing: '0.012em',
  },
  '& .cm-line.cm-md-live-hr-line': {
    minHeight: '18px',
  },
  '& .cm-line.cm-md-live-hr-line::after': {
    content: '""',
    position: 'absolute',
    left: '12px',
    right: '12px',
    top: '50%',
    height: '1px',
    background: 'var(--desktop-border)',
    transform: 'translateY(-50%)',
  },
  '& .cm-line.cm-md-live-setext-underline': {
    minHeight: '4px',
    lineHeight: '0.2',
    paddingTop: '0',
    paddingBottom: '0',
  },
})

function emitScroll() {
  if (controllerRef.value) {
    emit('scroll', controllerRef.value)
  }
}

function hideQuoteMenu() {
  quoteMenuVisible.value = false
  quoteSelection.value = null
}

function getQuoteSelectionPayload(view: EditorView | null) {
  if (!view) return null
  const range = view.state.selection.main
  if (range.empty) return null
  const text = view.state.sliceDoc(range.from, range.to)
  if (!text.trim()) return null
  const startLine = view.state.doc.lineAt(range.from)
  const endOffset = Math.max(range.to - 1, range.from)
  const endLine = view.state.doc.lineAt(endOffset)
  return {
    text,
    lineStart: startLine.number,
    lineEnd: endLine.number,
    columnStart: range.from - startLine.from + 1,
    columnEnd: endOffset - endLine.from + 1,
  } satisfies DesktopCodeEditorQuoteSelection
}

function openQuoteMenu(event: MouseEvent, view: EditorView) {
  const selection = getQuoteSelectionPayload(view)
  if (!selection) {
    hideQuoteMenu()
    return false
  }
  const menuWidth = 220
  const menuHeight = 52
  quoteSelection.value = selection
  quoteMenuVisible.value = true
  quoteMenuX.value = Math.max(12, Math.min(event.clientX, window.innerWidth - menuWidth - 12))
  quoteMenuY.value = Math.max(12, Math.min(event.clientY, window.innerHeight - menuHeight - 12))
  event.preventDefault()
  event.stopPropagation()
  return true
}

function emitQuoteSelection() {
  if (!quoteSelection.value) return
  emit('quote-selection', quoteSelection.value)
  hideQuoteMenu()
}

function clipboardIncludesImageData(event: ClipboardEvent) {
  const items = Array.from(event.clipboardData?.items || [])
  return items.some((item) => item.kind === 'file' && item.type.toLowerCase().startsWith('image/'))
}

function fileBasename(filePath: string) {
  return String(filePath || '').split(/[\\/]/).filter(Boolean).pop() || ''
}

function stripFileExtension(fileName: string) {
  return String(fileName || '').replace(/\.[^.]+$/, '')
}

function slugifyFilenameStem(value: string) {
  return String(value || '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 32)
}

function buildClipboardImageFilename(filePath: string) {
  const baseName = stripFileExtension(fileBasename(filePath))
  const stem = slugifyFilenameStem(baseName) || 'pasted-image'
  const stamp = new Date()
    .toISOString()
    .replace(/[-:]/g, '')
    .replace(/\..+$/, '')
    .replace('T', '-')
  return `${stem}-image-${stamp}.png`
}

function focusEditor() {
  const view = viewRef.value
  if (!view) return null
  view.focus()
  return view
}

function replaceSelection(
  insert: string,
  selection?: {
    anchor: number
    head?: number
  },
) {
  const view = focusEditor()
  if (!view) return
  const range = view.state.selection.main
  view.dispatch({
    changes: { from: range.from, to: range.to, insert },
    selection: selection ?? { anchor: range.from + insert.length },
  })
}

function insertMarkdownImage(target: string, altText?: string | null) {
  const view = focusEditor()
  if (!view) return
  const range = view.state.selection.main
  const selected = view.state.sliceDoc(range.from, range.to).trim()
  const alt = (selected || altText || 'image').replace(/\]/g, '\\]')
  const insert = `![${alt}](${target})`
  replaceSelection(insert, { anchor: range.from + insert.length })
}

function wrapSelection(prefix: string, suffix = prefix, placeholderText = '文本') {
  const view = focusEditor()
  if (!view) return
  const range = view.state.selection.main
  const selected = view.state.sliceDoc(range.from, range.to)
  const content = selected || placeholderText
  const insert = `${prefix}${content}${suffix}`
  const anchor = range.from + prefix.length
  const head = anchor + content.length
  replaceSelection(insert, { anchor, head })
}

function replaceSelectedLines(
  transform: (lines: string[]) => string[],
  placeholderText = '内容',
) {
  const view = focusEditor()
  if (!view) return
  const range = view.state.selection.main
  const startLine = view.state.doc.lineAt(range.from)
  const endLookup = Math.max(range.to, range.from)
  const endLine = view.state.doc.lineAt(endLookup)
  const blockFrom = startLine.from
  const blockTo = endLine.to
  const source = view.state.sliceDoc(blockFrom, blockTo)
  const baseLines = source.length ? source.split('\n') : [placeholderText]
  const nextLines = transform(baseLines)
  const insert = nextLines.join('\n')
  view.dispatch({
    changes: { from: blockFrom, to: blockTo, insert },
    selection: { anchor: blockFrom, head: blockFrom + insert.length },
  })
}

function insertHeading() {
  replaceSelectedLines((lines) => lines.map((line) => `## ${line || '标题'}`), '标题')
}

function insertUnorderedList() {
  replaceSelectedLines((lines) => lines.map((line) => `- ${line || '列表项'}`), '列表项')
}

function insertOrderedList() {
  replaceSelectedLines((lines) => lines.map((line, index) => `${index + 1}. ${line || '列表项'}`), '列表项')
}

function insertTaskList() {
  replaceSelectedLines((lines) => lines.map((line) => `- [ ] ${line || '待办事项'}`), '待办事项')
}

function insertQuoteBlock() {
  replaceSelectedLines((lines) => lines.map((line) => `> ${line || '引用内容'}`), '引用内容')
}

function insertInlineCode() {
  wrapSelection('`', '`', 'code')
}

function insertCodeFence() {
  const view = focusEditor()
  if (!view) return
  const range = view.state.selection.main
  const selected = view.state.sliceDoc(range.from, range.to)
  const content = selected || 'code'
  const insert = ['```', content, '```'].join('\n')
  const anchor = range.from + 4
  const head = anchor + content.length
  replaceSelection(insert, { anchor, head })
}

function insertLink() {
  const view = focusEditor()
  if (!view) return
  const range = view.state.selection.main
  const selected = view.state.sliceDoc(range.from, range.to).trim() || '链接文本'
  const url = 'https://example.com'
  const insert = `[${selected}](${url})`
  const urlStart = range.from + selected.length + 3
  const urlEnd = urlStart + url.length
  replaceSelection(insert, { anchor: urlStart, head: urlEnd })
}

function insertImage() {
  const view = focusEditor()
  if (!view) return
  const range = view.state.selection.main
  const alt = view.state.sliceDoc(range.from, range.to).trim() || '图片描述'
  const url = 'https://example.com/image.png'
  const insert = `![${alt}](${url})`
  const urlStart = range.from + alt.length + 4
  const urlEnd = urlStart + url.length
  replaceSelection(insert, { anchor: urlStart, head: urlEnd })
}

function insertTable() {
  const insert = [
    '| 列 1 | 列 2 | 列 3 |',
    '| --- | --- | --- |',
    '| 内容 | 内容 | 内容 |',
  ].join('\n')
  const firstCellStart = 2
  const firstCellEnd = firstCellStart + 3
  const view = focusEditor()
  if (!view) return
  const range = view.state.selection.main
  replaceSelection(insert, {
    anchor: range.from + firstCellStart,
    head: range.from + firstCellEnd,
  })
}

function insertDivider() {
  replaceSelection('\n---\n')
}

function triggerUndo() {
  const view = focusEditor()
  if (!view) return
  undo(view)
}

function triggerRedo() {
  const view = focusEditor()
  if (!view) return
  redo(view)
}

function triggerSave() {
  emit('request-save')
}

async function handleMarkdownImagePaste() {
  if (pastingImage.value) {
    message.warning('图片处理中，请稍后再试')
    return
  }
  if (props.readonly || !props.pasteImageHandler) {
    return
  }

  pastingImage.value = true
  try {
    const suggestedName = buildClipboardImageFilename(props.filePath)
    const sourcePath = await desktopApi.app.saveClipboardImage(suggestedName)
    if (!sourcePath) {
      message.warning('剪贴板里没有可插入的图片')
      return
    }
    const sourceName = fileBasename(sourcePath) || suggestedName
    const result = await props.pasteImageHandler({
      sourcePath,
      sourceName,
      filePath: props.filePath,
    })
    if (!result?.markdownTarget) {
      return
    }
    insertMarkdownImage(result.markdownTarget, result.altText || stripFileExtension(sourceName))
  } catch (error) {
    message.error(error instanceof Error ? error.message : '粘贴图片失败')
  } finally {
    pastingImage.value = false
  }
}

const markdownToolbarActions: MarkdownToolbarAction[] = [
  { key: 'bold', icon: 'format-bold', title: '粗体', run: () => wrapSelection('**', '**', '粗体') },
  { key: 'underline', icon: 'format-underline', title: '下划线', run: () => wrapSelection('<u>', '</u>', '下划线') },
  { key: 'italic', icon: 'format-italic', title: '斜体', run: () => wrapSelection('*', '*', '斜体') },
  { key: 'strike', icon: 'format-strike', title: '删除线', run: () => wrapSelection('~~', '~~', '删除线') },
  { key: 'heading', icon: 'format-heading', title: '标题', run: insertHeading },
  { key: 'sup', icon: 'format-superscript', title: '上标', run: () => wrapSelection('<sup>', '</sup>', '上标') },
  { key: 'sub', icon: 'format-subscript', title: '下标', run: () => wrapSelection('<sub>', '</sub>', '下标') },
  { key: 'ul', icon: 'list-unordered', title: '无序列表', run: insertUnorderedList },
  { key: 'ol', icon: 'list-ordered', title: '有序列表', run: insertOrderedList },
  { key: 'task', icon: 'list-task', title: '任务列表', run: insertTaskList },
  { key: 'code', icon: 'code-inline', title: '行内代码', run: insertInlineCode },
  { key: 'fence', icon: 'code-block', title: '代码块', run: insertCodeFence },
  { key: 'link', icon: 'link', title: '链接', run: insertLink },
  { key: 'image', icon: 'image', title: '图片', run: insertImage },
  { key: 'table', icon: 'table', title: '表格', run: insertTable },
  { key: 'quote', icon: 'quote', title: '引用', run: insertQuoteBlock },
  { key: 'divider', icon: 'divider', title: '分隔线', run: insertDivider },
  { key: 'undo', icon: 'rotate-left', title: '撤销', run: triggerUndo },
  { key: 'redo', icon: 'rotate-right', title: '重做', run: triggerRedo },
  { key: 'save', icon: 'save', title: '保存', run: triggerSave },
]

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
        syntaxHighlighting(codeSyntaxHighlightStyle),
        syntaxHighlighting(defaultHighlightStyle, { fallback: true }),
        syntaxHighlighting(markdownHeadingHighlightOverride),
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
        markdownInteractionCompartment.of(createMarkdownInteractionExtension(props.kind)),
        createQuoteSelectionExtension(),
        readOnlyCompartment.of(createReadOnlyExtension(props.readonly)),
        editorTheme,
        markdownLivePreviewTheme,
        updateListener,
      ],
    }),
    parent,
  })

  const controller = createCodeMirrorEditorController(view)
  view.dom.style.display = 'flex'
  view.dom.style.flexDirection = 'column'
  view.dom.style.height = '100%'
  view.dom.style.minHeight = '0'
  view.scrollDOM.style.overflowY = 'auto'
  view.scrollDOM.style.overflowX = 'hidden'
  view.scrollDOM.style.flex = '1 1 auto'
  view.scrollDOM.style.height = 'auto'
  view.scrollDOM.style.maxHeight = 'none'
  view.scrollDOM.style.minHeight = '0'
  view.scrollDOM.style.scrollbarGutter = 'stable'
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
        markdownInteractionCompartment.reconfigure(createMarkdownInteractionExtension(props.kind)),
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
  const handlePointerDown = (event: MouseEvent) => {
    if (event.button !== 0) return
    const target = event.target as Node | null
    if (target && contextMenuRef.value?.contains(target)) return
    hideQuoteMenu()
  }
  const handleGlobalContextMenu = (event: MouseEvent) => {
    const target = event.target as Node | null
    if (target && contextMenuRef.value?.contains(target)) return
    if (target && containerRef.value?.contains(target)) return
    hideQuoteMenu()
  }
  const handleKeydown = (event: KeyboardEvent) => {
    if (event.key === 'Escape') {
      hideQuoteMenu()
    }
  }
  const handleViewportChange = () => {
    hideQuoteMenu()
  }
  window.addEventListener('mousedown', handlePointerDown, true)
  window.addEventListener('contextmenu', handleGlobalContextMenu, true)
  window.addEventListener('keydown', handleKeydown, true)
  window.addEventListener('scroll', handleViewportChange, true)
  window.addEventListener('resize', handleViewportChange)
  detachContextMenuDismiss = () => {
    window.removeEventListener('mousedown', handlePointerDown, true)
    window.removeEventListener('contextmenu', handleGlobalContextMenu, true)
    window.removeEventListener('keydown', handleKeydown, true)
    window.removeEventListener('scroll', handleViewportChange, true)
    window.removeEventListener('resize', handleViewportChange)
  }
})

onBeforeUnmount(() => {
  detachContextMenuDismiss?.()
  detachContextMenuDismiss = null
  destroyEditor()
})
</script>

<template>
  <div
    class="desktop-code-editor"
    :class="{ 'desktop-code-editor--fill': fillHeight }"
  >
    <div v-if="isMarkdownToolbarEnabled" class="desktop-markdown-toolbar">
      <button
        v-for="action in markdownToolbarActions"
        :key="action.key"
        type="button"
        class="desktop-markdown-toolbar__action"
        :title="action.title"
        :aria-label="action.title"
        @click="action.run"
      >
        <DesktopIcon :name="action.icon" :size="14" :stroke-width="1.9" />
      </button>
    </div>
    <div ref="containerRef" class="desktop-code-editor__root" />
    <teleport to="body">
      <div
        v-if="quoteMenuVisible"
        ref="contextMenuRef"
        class="desktop-code-editor-context-menu"
        :style="{ left: `${quoteMenuX}px`, top: `${quoteMenuY}px` }"
      >
        <button
          type="button"
          class="desktop-code-editor-context-menu__item"
          @click="emitQuoteSelection"
        >
          引用选中内容到对话
        </button>
      </div>
    </teleport>
  </div>
</template>

<style scoped>
.desktop-code-editor {
  display: flex;
  flex-direction: column;
  width: 100%;
  height: 420px;
  min-height: 0;
  min-width: 0;
  overflow: hidden;
}

.desktop-code-editor--fill {
  width: 100%;
  height: 100%;
  min-height: 0;
  min-width: 0;
  flex: 1 1 auto;
  overflow: hidden;
}

.desktop-code-editor__root {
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

.desktop-code-editor :deep(.cm-editor) {
  width: 100%;
  height: 100%;
  min-height: 0;
  min-width: 0;
  max-height: 100%;
  overflow: hidden;
}

.desktop-code-editor--fill :deep(.cm-editor) {
  min-height: 0;
}

.desktop-code-editor :deep(.cm-scroller) {
  width: 100%;
  height: 100%;
  min-height: 0;
  min-width: 0;
}

.desktop-code-editor :deep(.cm-line) {
  transition:
    background-color 120ms ease,
    color 120ms ease,
    border-color 120ms ease,
    box-shadow 120ms ease,
    padding 120ms ease;
}

.desktop-code-editor-context-menu {
  position: fixed;
  z-index: 5000;
  min-width: 180px;
  padding: 6px;
  border: 1px solid var(--desktop-border);
  border-radius: 12px;
  background: var(--desktop-panel-strong);
  box-shadow: 0 16px 40px rgba(15, 23, 42, 0.16);
}

.desktop-code-editor-context-menu__item {
  width: 100%;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: var(--desktop-text);
  padding: 8px 10px;
  text-align: left;
  font-size: 13px;
  line-height: 1.4;
  cursor: pointer;
}

.desktop-code-editor-context-menu__item:hover {
  background: color-mix(in srgb, var(--desktop-brand-soft) 28%, transparent);
  color: var(--desktop-brand-strong);
}

.desktop-code-editor :deep(.cm-focused) {
  outline: none;
}

.desktop-code-editor {
  --md-live-block-gap-tight: 6px;
  --md-live-block-gap: 16px;
  --md-live-block-radius: 12px;
  --md-live-inline-radius: 8px;
}

.desktop-markdown-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: center;
  flex: 0 0 auto;
  padding: 8px 10px;
  border-bottom: 1px solid var(--desktop-border);
}

.desktop-markdown-toolbar__action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  padding: 0;
  border: 1px solid var(--desktop-border);
  border-radius: 8px;
  background: color-mix(in srgb, var(--desktop-panel) 92%, white 8%);
  color: var(--desktop-text);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.01em;
  transition:
    border-color 120ms ease,
    background-color 120ms ease,
    color 120ms ease,
    transform 120ms ease;
}

.desktop-markdown-toolbar__action:hover {
  border-color: color-mix(in srgb, var(--desktop-brand) 45%, var(--desktop-border));
  background: color-mix(in srgb, var(--desktop-brand-soft) 28%, var(--desktop-panel-strong));
  color: var(--desktop-brand-strong);
}

.desktop-markdown-toolbar__action:active {
  transform: translateY(1px);
}
</style>
