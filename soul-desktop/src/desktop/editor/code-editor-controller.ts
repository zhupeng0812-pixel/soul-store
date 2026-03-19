import type { EditorView } from '@codemirror/view'

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

export interface DesktopCodeEditorController {
  getSourceLine(): number
  scrollBy(deltaY: number): void
}

export function createCodeMirrorEditorController(view: EditorView): DesktopCodeEditorController {
  return {
    getSourceLine() {
      const scrollTop = Math.max(view.scrollDOM.scrollTop, 0)
      const lineBlock = view.lineBlockAtHeight(scrollTop)
      const lineNumber = Math.max(view.state.doc.lineAt(lineBlock.from).number - 1, 0)
      const progress = clamp((scrollTop - lineBlock.top) / Math.max(lineBlock.height, 1), 0, 1)
      return lineNumber + progress
    },
    scrollBy(deltaY: number) {
      view.scrollDOM.scrollTop += deltaY
    },
  }
}
