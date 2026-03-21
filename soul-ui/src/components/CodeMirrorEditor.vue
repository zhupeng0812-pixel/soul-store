<script setup lang="ts">
/**
 * CodeMirrorEditor —— 基于 CodeMirror 6 的文本编辑/预览组件
 *
 * 特性：
 *  - 虚拟滚动（只渲染可视区域），支持百万行文件不卡顿
 *  - 语法高亮（按文件扩展名懒加载语言包，不影响初始 bundle）
 *  - 自动换行动态切换（Compartment，无需重建 EditorState）
 *  - 只读/编辑模式动态切换（Compartment）
 *  - 暴露 getContent() / setContent() 供父组件调用
 */
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import { EditorView, basicSetup } from 'codemirror'
import { EditorState, Compartment, type Extension } from '@codemirror/state'

const props = defineProps<{
  content: string
  filename: string
  readonly?: boolean
  wordWrap?: boolean
}>()
const emit = defineEmits<{
  change: [content: string]
}>()

const containerRef = ref<HTMLDivElement | null>(null)
let view: EditorView | null = null

const readonlyComp = new Compartment()
const wordWrapComp  = new Compartment()

// ── 语言懒加载 ─────────────────────────────────────────────
async function getLangExtension(filename: string): Promise<Extension[]> {
  const ext      = (filename.split('.').pop() ?? '').toLowerCase()
  const baseName = filename.toLowerCase()
  try {
    if (ext === 'json') {
      const { json } = await import('@codemirror/lang-json')
      return [json()]
    }
    if (['ts', 'tsx'].includes(ext)) {
      const { javascript } = await import('@codemirror/lang-javascript')
      return [javascript({ typescript: true, jsx: ext === 'tsx' })]
    }
    if (['js', 'jsx', 'mjs', 'cjs', 'vue'].includes(ext)) {
      const { javascript } = await import('@codemirror/lang-javascript')
      return [javascript({ jsx: ['jsx', 'vue'].includes(ext) })]
    }
    if (ext === 'py') {
      const { python } = await import('@codemirror/lang-python')
      return [python()]
    }
    if (['html', 'htm'].includes(ext)) {
      const { html } = await import('@codemirror/lang-html')
      return [html()]
    }
    if (['css', 'scss', 'less'].includes(ext)) {
      const { css } = await import('@codemirror/lang-css')
      return [css()]
    }
    if (ext === 'xml') {
      const { xml } = await import('@codemirror/lang-xml')
      return [xml()]
    }
    if (['md', 'mdx', 'rst', 'markdown'].includes(ext)) {
      const { markdown } = await import('@codemirror/lang-markdown')
      return [markdown()]
    }
    if (ext === 'sql') {
      const { sql } = await import('@codemirror/lang-sql')
      return [sql()]
    }
    if (['yaml', 'yml'].includes(ext)) {
      const { StreamLanguage } = await import('@codemirror/language')
      const { yaml } = await import('@codemirror/legacy-modes/mode/yaml')
      return [StreamLanguage.define(yaml)]
    }
    if (['sh', 'bash', 'zsh', 'fish'].includes(ext)) {
      const { StreamLanguage } = await import('@codemirror/language')
      const { shell } = await import('@codemirror/legacy-modes/mode/shell')
      return [StreamLanguage.define(shell)]
    }
    if (ext === 'toml') {
      const { StreamLanguage } = await import('@codemirror/language')
      const { toml } = await import('@codemirror/legacy-modes/mode/toml')
      return [StreamLanguage.define(toml)]
    }
    if (baseName === 'dockerfile' || ext === 'dockerfile') {
      const { StreamLanguage } = await import('@codemirror/language')
      const { dockerFile } = await import('@codemirror/legacy-modes/mode/dockerfile')
      return [StreamLanguage.define(dockerFile)]
    }
  } catch { /* 降级为纯文本 */ }
  return []
}

// ── 生命周期 ────────────────────────────────────────────────
onMounted(async () => {
  if (!containerRef.value) return
  const langExt = await getLangExtension(props.filename)
  const state = EditorState.create({
    doc: props.content,
    extensions: [
      basicSetup,
      readonlyComp.of(EditorState.readOnly.of(props.readonly ?? true)),
      wordWrapComp.of(props.wordWrap ? EditorView.lineWrapping : []),
      ...langExt,
      // 基础样式修正：让编辑器充满容器
      EditorView.theme({
        // width: 100% 防止编辑器在 flex 容器中横向溢出
        '&': { height: '100%', width: '100%', maxWidth: '100%', fontSize: '0.8125rem' },
        '.cm-scroller': {
          fontFamily: '"JetBrains Mono", "Fira Code", Consolas, "Courier New", monospace',
          overflow: 'auto',   // 长行在此横向滚动，不向外溢出
        },
        '.cm-content': { minHeight: '100%' },
        '&.cm-focused': { outline: 'none' },
      }),
      EditorView.updateListener.of((update) => {
        if (update.docChanged) {
          emit('change', update.state.doc.toString())
        }
      }),
    ],
  })
  view = new EditorView({ state, parent: containerRef.value })
})

onBeforeUnmount(() => {
  view?.destroy()
  view = null
})

// ── 动态重配（Compartment，不重建 EditorState）──────────────
watch(() => props.readonly, (val) => {
  view?.dispatch({ effects: readonlyComp.reconfigure(EditorState.readOnly.of(val ?? true)) })
})

watch(() => props.wordWrap, (val) => {
  view?.dispatch({ effects: wordWrapComp.reconfigure(val ? EditorView.lineWrapping : []) })
})

// ── 对外 API ────────────────────────────────────────────────
function getContent(): string {
  return view?.state.doc.toString() ?? props.content
}

function setContent(content: string) {
  if (!view) return
  view.dispatch({
    changes: { from: 0, to: view.state.doc.length, insert: content },
  })
}

defineExpose({ getContent, setContent })
</script>

<template>
  <!-- min-w-0 是关键：flex 子元素默认 min-width: auto，会撑破父容器；
       overflow-hidden 确保任何超出内容不外溢到页面 -->
  <div ref="containerRef" class="cm-host h-full w-full min-w-0 overflow-hidden" />
</template>

<style scoped>
/* 编辑器充满容器，不允许横向撑大 */
.cm-host :deep(.cm-editor) {
  height: 100%;
  width: 100%;
  max-width: 100%;
}
/* 长行横向滚动在 scroller 层消化，不外溢 */
.cm-host :deep(.cm-scroller) {
  overflow: auto;
}
</style>
