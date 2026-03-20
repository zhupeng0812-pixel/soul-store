import { nextTick, onBeforeUnmount, shallowRef, watch, type Ref } from 'vue'
import type { Editor } from 'codemirror'

const codeLineClass = 'code-line'

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

function getParentsWithTagName<T extends HTMLElement>(element: HTMLElement, tagName: string): T[] {
  const parents: T[] = []
  for (let parent = element.parentElement; parent; parent = parent.parentElement) {
    if (parent.tagName === tagName) {
      parents.push(parent as T)
    }
  }
  return parents
}

class CodeLineElement {
  private readonly detailParentElements: readonly HTMLDetailsElement[]

  constructor(
    readonly element: HTMLElement,
    readonly line: number,
  ) {
    this.detailParentElements = getParentsWithTagName<HTMLDetailsElement>(element, 'DETAILS')
  }

  get isVisible() {
    if (this.detailParentElements.some((entry) => !entry.open)) {
      return false
    }

    const style = window.getComputedStyle(this.element)
    if (style.display === 'none' || style.visibility === 'hidden') {
      return false
    }

    const bounds = this.element.getBoundingClientRect()
    return bounds.height > 0 && bounds.width > 0
  }
}

function getMarkdownRoot(previewContainer: HTMLElement) {
  return previewContainer.querySelector<HTMLElement>('.desktop-markdown-preview') || previewContainer
}

function collectCodeLineElements(previewContainer: HTMLElement) {
  const markdownRoot = getMarkdownRoot(previewContainer)
  const elements: CodeLineElement[] = [new CodeLineElement(previewContainer, -1)]

  for (const element of markdownRoot.getElementsByClassName(codeLineClass)) {
    if (!(element instanceof HTMLElement)) {
      continue
    }

    const line = Number(element.getAttribute('data-line'))
    if (Number.isNaN(line)) {
      continue
    }

    if (element.tagName === 'CODE' && element.parentElement?.tagName === 'PRE') {
      elements.push(new CodeLineElement(element.parentElement, line))
    } else if (element.tagName === 'UL' || element.tagName === 'OL') {
      continue
    } else {
      elements.push(new CodeLineElement(element, line))
    }
  }

  return elements
}

function getElementBounds(previewContainer: HTMLElement, entry: CodeLineElement) {
  const elementRect = entry.element.getBoundingClientRect()
  const containerRect = previewContainer.getBoundingClientRect()
  const top = previewContainer.scrollTop + (elementRect.top - containerRect.top)

  const childCodeLine = entry.element.querySelector(`.${codeLineClass}`)
  if (childCodeLine instanceof HTMLElement) {
    const childRect = childCodeLine.getBoundingClientRect()
    return {
      top,
      height: Math.max(1, childRect.top - elementRect.top),
    }
  }

  return {
    top,
    height: Math.max(1, elementRect.height),
  }
}

function getElementsForSourceLine(
  targetLine: number,
  codeLineElements: readonly CodeLineElement[],
) {
  const lineNumber = Math.floor(targetLine)
  let previous = codeLineElements[0] || null

  for (const entry of codeLineElements) {
    if (entry.line === lineNumber) {
      return { previous: entry, next: undefined }
    }
    if (entry.line > lineNumber) {
      return { previous, next: entry }
    }
    previous = entry
  }

  return { previous, next: undefined }
}

function resolveEditorSourceLine(editor: Editor) {
  const scrollInfo = editor.getScrollInfo()
  const topLine = editor.lineAtHeight(scrollInfo.top, 'local')
  const topLineStart = editor.heightAtLine(topLine, 'local', true)
  const nextLineStart = editor.heightAtLine(topLine + 1, 'local', true)
  const lineHeight = Math.max(nextLineStart - topLineStart, editor.defaultTextHeight(), 1)
  const progress = clamp((scrollInfo.top - topLineStart) / lineHeight, 0, 1)
  return topLine + progress
}

function resolvePreviewScrollTop(
  sourceLine: number,
  previewContainer: HTMLElement,
  codeLineElements: readonly CodeLineElement[],
) {
  const maxScrollTop = Math.max(previewContainer.scrollHeight - previewContainer.clientHeight, 0)
  if (maxScrollTop <= 0) {
    return 0
  }

  if (sourceLine <= 0 || codeLineElements.length <= 1) {
    return 0
  }

  const { previous, next } = getElementsForSourceLine(sourceLine, codeLineElements)
  if (!previous) {
    return 0
  }

  const previousBounds = getElementBounds(previewContainer, previous)
  let targetScrollTop = previousBounds.top

  if (next && next.line !== previous.line) {
    const betweenProgress = clamp(
      (sourceLine - previous.line) / Math.max(next.line - previous.line, 1),
      0,
      1,
    )
    const previousEnd = previousBounds.top + previousBounds.height
    const nextBounds = getElementBounds(previewContainer, next)
    const betweenHeight = nextBounds.top - previousEnd
    targetScrollTop = previousEnd + betweenHeight * betweenProgress
  } else {
    const progressWithinElement = clamp(sourceLine - Math.floor(sourceLine), 0, 1)
    targetScrollTop = previousBounds.top + previousBounds.height * progressWithinElement
  }

  return clamp(targetScrollTop, 0, maxScrollTop)
}

export function useMarkdownPreviewSync(options: {
  enabled: Ref<boolean>
  previewHtml: Ref<string>
  previewContainer: Ref<HTMLElement | null>
}) {
  const editorRef = shallowRef<Editor | null>(null)
  const codeLineElementsRef = shallowRef<CodeLineElement[]>([])
  let frameId = 0
  let previewResizeObserver: ResizeObserver | null = null

  function stopScheduledSync() {
    if (!frameId) return
    cancelAnimationFrame(frameId)
    frameId = 0
  }

  function refreshCodeLineElements() {
    const previewContainer = options.previewContainer.value
    codeLineElementsRef.value = previewContainer
      ? collectCodeLineElements(previewContainer)
      : []
  }

  function syncNow() {
    const editor = editorRef.value
    const previewContainer = options.previewContainer.value
    if (!options.enabled.value || !editor || !previewContainer) {
      return
    }

    previewContainer.scrollTop = resolvePreviewScrollTop(
      resolveEditorSourceLine(editor),
      previewContainer,
      codeLineElementsRef.value,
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

    const markdownRoot = target.querySelector<HTMLElement>('.desktop-markdown-preview')
    if (markdownRoot) {
      previewResizeObserver.observe(markdownRoot)
    }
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
    [options.enabled, options.previewHtml, options.previewContainer],
    async ([enabled, _previewHtml, previewContainer]) => {
      resetPreviewResizeObserver(previewContainer)
      if (!enabled) {
        codeLineElementsRef.value = []
        return
      }
      await nextTick()
      refreshCodeLineElements()
      scheduleSync()
    },
    { immediate: true },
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
