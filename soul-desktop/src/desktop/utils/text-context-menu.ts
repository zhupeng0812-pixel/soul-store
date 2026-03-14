import { computed, nextTick, ref } from 'vue'

export type DesktopTextContextMenuAction = 'cut' | 'copy' | 'paste' | 'selectAll'

export interface DesktopTextContextMenuItem {
  key: DesktopTextContextMenuAction
  label: string
  disabled?: boolean
}

interface UseTextContextMenuOptions {
  getTarget: () => HTMLTextAreaElement | null
  getValue: () => string
  setValue: (value: string) => void
}

function clamp(value: number, min: number, max: number) {
  return Math.min(Math.max(value, min), max)
}

export function useTextContextMenu(options: UseTextContextMenuOptions) {
  const show = ref(false)
  const x = ref(0)
  const y = ref(0)
  const activeTarget = ref<HTMLTextAreaElement | null>(null)
  const selectionLength = ref(0)
  const hasValue = ref(false)
  const editable = ref(true)

  const menuOptions = computed<DesktopTextContextMenuItem[]>(() => [
    {
      key: 'cut',
      label: '剪切',
      disabled: !editable.value || selectionLength.value === 0,
    },
    {
      key: 'copy',
      label: '复制',
      disabled: selectionLength.value === 0,
    },
    {
      key: 'paste',
      label: '粘贴',
      disabled: !editable.value,
    },
    {
      key: 'selectAll',
      label: '全选',
      disabled: !hasValue.value,
    },
  ])

  function syncTargetState(target: HTMLTextAreaElement) {
    activeTarget.value = target
    selectionLength.value = Math.max((target.selectionEnd ?? 0) - (target.selectionStart ?? 0), 0)
    hasValue.value = options.getValue().length > 0
    editable.value = !target.readOnly && !target.disabled
  }

  function close() {
    show.value = false
  }

  function open(event: MouseEvent) {
    const eventTarget =
      event.target instanceof HTMLElement
        ? (event.target.closest('textarea') as HTMLTextAreaElement | null)
        : null
    const target = eventTarget ?? options.getTarget()
    if (!target) return

    target.focus({ preventScroll: true })
    syncTargetState(target)

    const menuWidth = 184
    const menuHeight = menuOptions.value.length * 36 + 10
    x.value = clamp(event.clientX, 8, window.innerWidth - menuWidth - 8)
    y.value = clamp(event.clientY, 8, window.innerHeight - menuHeight - 8)
    show.value = true
  }

  async function copySelection(target: HTMLTextAreaElement) {
    const value = options.getValue()
    const start = target.selectionStart ?? 0
    const end = target.selectionEnd ?? start
    const selectedText = value.slice(start, end)
    if (!selectedText) return

    try {
      await navigator.clipboard.writeText(selectedText)
      return
    } catch {
      target.focus({ preventScroll: true })
      document.execCommand('copy')
    }
  }

  async function cutSelection(target: HTMLTextAreaElement) {
    const value = options.getValue()
    const start = target.selectionStart ?? 0
    const end = target.selectionEnd ?? start
    if (start === end) return

    await copySelection(target)
    options.setValue(`${value.slice(0, start)}${value.slice(end)}`)
    await nextTick()
    target.focus({ preventScroll: true })
    target.setSelectionRange(start, start)
  }

  async function pasteFromClipboard(target: HTMLTextAreaElement) {
    let text = ''
    try {
      text = await navigator.clipboard.readText()
    } catch {
      target.focus({ preventScroll: true })
      document.execCommand('paste')
      return
    }

    const value = options.getValue()
    const start = target.selectionStart ?? value.length
    const end = target.selectionEnd ?? start
    options.setValue(`${value.slice(0, start)}${text}${value.slice(end)}`)
    await nextTick()
    const nextCursor = start + text.length
    target.focus({ preventScroll: true })
    target.setSelectionRange(nextCursor, nextCursor)
  }

  async function select(action: DesktopTextContextMenuAction) {
    const target = activeTarget.value ?? options.getTarget()
    if (!target) {
      close()
      return
    }

    if (action === 'cut' && editable.value) {
      await cutSelection(target)
    }
    if (action === 'copy') {
      await copySelection(target)
    }
    if (action === 'paste' && editable.value) {
      await pasteFromClipboard(target)
    }
    if (action === 'selectAll') {
      target.focus({ preventScroll: true })
      target.setSelectionRange(0, options.getValue().length)
    }

    syncTargetState(target)
    close()
  }

  return {
    show,
    x,
    y,
    options: menuOptions,
    open,
    close,
    select,
  }
}
