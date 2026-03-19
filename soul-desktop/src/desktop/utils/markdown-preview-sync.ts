import { nextTick, onBeforeUnmount, shallowRef, watch, type Ref } from 'vue'
import type { Editor } from 'codemirror'

import type { MarkdownPreviewBlock } from './markdown-preview'

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

function buildPreviewSelector(blockId: string) {
  return `[data-block-id="${blockId}"]`
}

function resolveBlockAnchorOffset(
  previewContainer: HTMLElement,
  blockNode: HTMLElement | null,
) {
  if (!blockNode) return 0
  const anchor = (blockNode.firstElementChild as HTMLElement | null) || blockNode
  const previewRect = previewContainer.getBoundingClientRect()
  const anchorRect = anchor.getBoundingClientRect()
  return previewContainer.scrollTop + (anchorRect.top - previewRect.top)
}

function resolveBlockIndex(sourceLine: number, blocks: MarkdownPreviewBlock[]) {
  const directMatchIndex = blocks.findIndex((item) => sourceLine >= item.startLine && sourceLine <= item.endLine)
  if (directMatchIndex >= 0) return directMatchIndex
  const nextBlockIndex = blocks.findIndex((item) => sourceLine < item.startLine)
  if (nextBlockIndex >= 0) {
    return Math.max(nextBlockIndex - 1, 0)
  }
  return Math.max(blocks.length - 1, 0)
}

function resolvePreviewScrollTop(
  editor: Editor,
  previewContainer: HTMLElement,
  blocks: MarkdownPreviewBlock[],
) {
  const maxPreviewScrollTop = Math.max(previewContainer.scrollHeight - previewContainer.clientHeight, 0)
  if (maxPreviewScrollTop <= 0) {
    return 0
  }

  const scrollInfo = editor.getScrollInfo()
  const maxEditorScrollTop = Math.max(scrollInfo.height - scrollInfo.clientHeight, 0)
  if (!blocks.length || maxEditorScrollTop <= 0) {
    return maxPreviewScrollTop * clamp(scrollInfo.top / Math.max(maxEditorScrollTop, 1), 0, 1)
  }

  const topLine = editor.lineAtHeight(scrollInfo.top, 'local')
  const topLineStart = editor.heightAtLine(topLine, 'local', true)
  const nextLineStart = editor.heightAtLine(topLine + 1, 'local', true)
  const fallbackLineHeight = Math.max(editor.defaultTextHeight(), 1)
  const lineHeight = Math.max(nextLineStart - topLineStart, fallbackLineHeight)
  const lineProgress = clamp((scrollInfo.top - topLineStart) / lineHeight, 0, 1)
  const sourceLine = topLine + 1

  const blockIndex = resolveBlockIndex(sourceLine, blocks)
  const block = blocks[blockIndex]
  const nextBlock = blocks[blockIndex + 1] || null

  if (!block) {
    return maxPreviewScrollTop * clamp(scrollInfo.top / Math.max(maxEditorScrollTop, 1), 0, 1)
  }

  const blockNode = previewContainer.querySelector<HTMLElement>(buildPreviewSelector(block.id))
  if (!blockNode) {
    return maxPreviewScrollTop * clamp(scrollInfo.top / Math.max(maxEditorScrollTop, 1), 0, 1)
  }

  const nextBlockNode = nextBlock
    ? previewContainer.querySelector<HTMLElement>(buildPreviewSelector(nextBlock.id))
    : null
  const currentBlockTop = resolveBlockAnchorOffset(previewContainer, blockNode)
  const nextBlockTop = nextBlockNode
    ? resolveBlockAnchorOffset(previewContainer, nextBlockNode)
    : previewContainer.scrollHeight
  const sourceSegmentEndExclusive = nextBlock?.startLine || (block.endLine + 1)
  const sourceSegmentLineCount = Math.max(sourceSegmentEndExclusive - block.startLine, 1)
  const sourceSegmentOffset = clamp(sourceLine - block.startLine + lineProgress, 0, sourceSegmentLineCount)
  const segmentProgress = clamp(sourceSegmentOffset / sourceSegmentLineCount, 0, 1)
  const targetScrollTop =
    currentBlockTop + (nextBlockTop - currentBlockTop) * segmentProgress - 12

  return clamp(targetScrollTop, 0, maxPreviewScrollTop)
}

export function useMarkdownPreviewSync(options: {
  enabled: Ref<boolean>
  previewBlocks: Ref<MarkdownPreviewBlock[]>
  previewContainer: Ref<HTMLElement | null>
}) {
  const editorRef = shallowRef<Editor | null>(null)
  let frameId = 0
  let previewResizeObserver: ResizeObserver | null = null

  function stopScheduledSync() {
    if (!frameId) return
    cancelAnimationFrame(frameId)
    frameId = 0
  }

  function syncNow() {
    const editor = editorRef.value
    const previewContainer = options.previewContainer.value
    if (!options.enabled.value || !editor || !previewContainer) {
      return
    }
    previewContainer.scrollTop = resolvePreviewScrollTop(
      editor,
      previewContainer,
      options.previewBlocks.value,
    )
  }

  function scheduleSync() {
    stopScheduledSync()
    frameId = requestAnimationFrame(() => {
      frameId = 0
      syncNow()
    })
  }

  function resetPreviewResizeObserver(target: HTMLElement | null) {
    previewResizeObserver?.disconnect()
    previewResizeObserver = null
    if (!target || typeof ResizeObserver === 'undefined') return
    previewResizeObserver = new ResizeObserver(() => {
      scheduleSync()
    })
    previewResizeObserver.observe(target)
  }

  function handleEditorReady(editor: Editor) {
    editorRef.value = editor
    scheduleSync()
  }

  function handleEditorScroll(editor?: Editor) {
    if (editor) {
      editorRef.value = editor
    }
    syncNow()
  }

  function handlePreviewWheel(event: WheelEvent) {
    if (!options.enabled.value || !editorRef.value) return
    event.preventDefault()
    const scrollInfo = editorRef.value.getScrollInfo()
    editorRef.value.scrollTo(null, scrollInfo.top + event.deltaY)
    scheduleSync()
  }

  watch(
    [options.enabled, options.previewBlocks, options.previewContainer],
    async ([enabled, _blocks, previewContainer]) => {
      resetPreviewResizeObserver(previewContainer)
      if (!enabled) return
      await nextTick()
      scheduleSync()
    },
    { immediate: true, deep: true },
  )

  if (typeof window !== 'undefined') {
    const handleWindowResize = () => {
      scheduleSync()
    }
    window.addEventListener('resize', handleWindowResize)
    onBeforeUnmount(() => {
      window.removeEventListener('resize', handleWindowResize)
    })
  }

  onBeforeUnmount(() => {
    stopScheduledSync()
    previewResizeObserver?.disconnect()
    previewResizeObserver = null
  })

  return {
    handleEditorReady,
    handleEditorScroll,
    handlePreviewWheel,
    scheduleSync,
  }
}
