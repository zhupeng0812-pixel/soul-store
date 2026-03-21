import { mount, flushPromises } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { combinedLightCssVariables } from '@toeverything/theme'
import BlockSuiteMarkdownEditor from '../BlockSuiteMarkdownEditor.vue'
import blockSuiteMarkdownEditorSource from '../BlockSuiteMarkdownEditor.vue?raw'

const nativeAppendChild = HTMLElement.prototype.appendChild

const mocked = vi.hoisted(() => {
  const rootAddedOn = vi.fn()
  const blockUpdatedOn = vi.fn(() => ({ dispose: vi.fn() }))
  const slashHandleInput = vi.fn()
  const markdownImportToDoc = vi.fn(async () => 'doc-1')
  const markdownFromDocSnapshot = vi.fn<(payload?: unknown) => Promise<{ file: string }>>(
    async () => ({ file: '# title' }),
  )
  const jobDocToSnapshot = vi.fn(() => ({}))
  const syncInlineRange = vi.fn()
  const inlineToDomRange = vi.fn(() => ({
    getBoundingClientRect: () => ({
      left: 12,
      bottom: 34,
      width: 12,
      height: 16,
    }),
  }))
  const inlineGetNativeRange = vi.fn(() => null)
  const inlineEditor = {
    getInlineRange: vi.fn(() => ({ index: 1, length: 0 })),
    getNativeRange: inlineGetNativeRange,
    getTextPoint: vi.fn(() => [{ textContent: '/' }, 1]),
    syncInlineRange,
    toDomRange: inlineToDomRange,
    yText: {
      toString: vi.fn(() => '/'),
    },
  }
  const hostSelectionFind = vi.fn(() => ({ blockId: 'block-1' }))
  const hostViewGetWidget = vi.fn(() => ({
    _handleInput: slashHandleInput,
    config: {
      triggerKeys: ['/'],
      ignoreBlockTypes: ['affine:code'],
      items: [],
      maxHeight: 344,
      tooltipTimeout: 800,
    },
  }))
  const mockDoc = {
    id: 'doc-1',
    root: { id: 'root-1' },
    getBlock: vi.fn(() => ({
      model: {
        id: 'block-1',
        flavour: 'affine:paragraph',
      },
    })),
    slots: {
      rootAdded: {
        on: rootAddedOn,
      },
      blockUpdated: {
        on: blockUpdatedOn,
      },
    },
    load: vi.fn(),
    addBlock: vi.fn(),
  }

  const collectionGetDoc = vi.fn(() => mockDoc)
  const collectionDispose = vi.fn()
  const connectedDocs: string[] = []

  class MockPageRoot extends HTMLElement {}
  class MockNote extends HTMLElement {}
  class MockSurface extends HTMLElement {}
  class MockSlashMenu extends HTMLElement {
    private readonly menuElement: HTMLDivElement

    constructor(_inlineEditor?: unknown, _abortController?: AbortController) {
      super()
      const root = this.attachShadow({ mode: 'open' })
      const innerHost = document.createElement('inner-slash-menu')
      const innerRoot = innerHost.attachShadow({ mode: 'open' })
      this.menuElement = document.createElement('div')
      this.menuElement.className = 'slash-menu'
      this.menuElement.style.display = 'block'
      this.menuElement.style.visibility = 'visible'
      this.menuElement.style.width = '258px'
      this.menuElement.style.height = '344px'
      Object.defineProperty(this.menuElement, 'getBoundingClientRect', {
        value: () => ({
          width: 258,
          height: 344,
          top: 24,
          left: 16,
          right: 274,
          bottom: 368,
        }),
      })
      innerRoot.appendChild(this.menuElement)
      root.appendChild(innerHost)
    }

    updatePosition(position: { x: string; y: string; height: number }) {
      this.menuElement.style.transform = `translate(${position.x}, ${position.y})`
      this.menuElement.style.maxHeight = `${position.height}px`
    }

    override getBoundingClientRect() {
      return {
        width: 180,
        height: 240,
      } as DOMRect
    }
  }
  class MockSlashMenuWidget extends HTMLElement {}
  class MockInnerSlashMenu extends HTMLElement {}
  class MockIconButton extends HTMLElement {}

  class MockAffineEditorContainer extends HTMLElement {
    doc: typeof mockDoc | undefined
    mode = 'page'
    pageSpecs: unknown[] = []
    autofocus = false
    host = {
      selection: {
        find: hostSelectionFind,
      },
      view: {
        getBlock: vi.fn(() => ({ id: 'root-1' })),
        getWidget: hostViewGetWidget,
      },
    }

    connectedCallback() {
      if (!this.doc) {
        throw new Error('doc missing before mount')
      }
      connectedDocs.push(this.doc.id)
      this.doc.slots.rootAdded.on(() => {})
    }
  }

  const blockEffects = vi.fn(() => {
    if (!window.customElements.get('affine-page-root')) {
      window.customElements.define('affine-page-root', MockPageRoot)
    }
    if (!window.customElements.get('affine-note')) {
      window.customElements.define('affine-note', MockNote)
    }
    if (!window.customElements.get('affine-surface')) {
      window.customElements.define('affine-surface', MockSurface)
    }
    if (!window.customElements.get('affine-slash-menu')) {
      window.customElements.define('affine-slash-menu', MockSlashMenu)
    }
    if (!window.customElements.get('affine-slash-menu-widget')) {
      window.customElements.define('affine-slash-menu-widget', MockSlashMenuWidget)
    }
    if (!window.customElements.get('inner-slash-menu')) {
      window.customElements.define('inner-slash-menu', MockInnerSlashMenu)
    }
    if (!window.customElements.get('icon-button')) {
      window.customElements.define('icon-button', MockIconButton)
    }
  })

  return {
    rootAddedOn,
    blockUpdatedOn,
    mockDoc,
    collectionGetDoc,
    collectionDispose,
    connectedDocs,
    blockEffects,
    slashHandleInput,
    markdownImportToDoc,
    markdownFromDocSnapshot,
    jobDocToSnapshot,
    syncInlineRange,
    inlineToDomRange,
    inlineGetNativeRange,
    inlineEditor,
    hostSelectionFind,
    hostViewGetWidget,
    MockAffineEditorContainer,
  }
})

vi.mock('@blocksuite/affine-components/rich-text', () => ({
  getInlineEditorByModel: vi.fn(() => mocked.inlineEditor),
}))

vi.mock('@blocksuite/blocks', () => ({
  MarkdownAdapter: class {
    fromDocSnapshot(payload?: unknown) {
      return mocked.markdownFromDocSnapshot(payload)
    }
  },
  MarkdownTransformer: {
    importMarkdownToDoc: mocked.markdownImportToDoc,
  },
  PageEditorBlockSpecs: [],
}))

vi.mock('@blocksuite/blocks/effects', () => ({
  effects: mocked.blockEffects,
}))

vi.mock('@blocksuite/blocks/schemas', () => ({
  AffineSchemas: [],
}))

vi.mock('@blocksuite/presets', () => ({
  AffineEditorContainer: mocked.MockAffineEditorContainer,
}))

vi.mock('@blocksuite/presets/effects', () => ({
  effects: () => {
    if (!window.customElements.get('affine-editor-container')) {
      window.customElements.define('affine-editor-container', mocked.MockAffineEditorContainer)
    }
  },
}))

vi.mock('@blocksuite/block-std', () => ({
  EditorHost: class MockEditorHost extends HTMLElement {},
}))

vi.mock('@blocksuite/store', () => ({
  Schema: class {
    register() {
      return this
    }
  },
  DocCollection: class {
    meta = {
      initialize: vi.fn(),
    }

    createDoc() {
      return mocked.mockDoc
    }

    getDoc() {
      return mocked.collectionGetDoc()
    }

    dispose() {
      mocked.collectionDispose()
    }
  },
  Job: class {
    assetsManager = {}

    constructor(_config: unknown) {}

    docToSnapshot() {
      return mocked.jobDocToSnapshot()
    }
  },
}))

describe('BlockSuiteMarkdownEditor', () => {
  beforeEach(() => {
    mocked.slashHandleInput.mockClear()
    mocked.markdownImportToDoc.mockClear()
    mocked.markdownImportToDoc.mockResolvedValue('doc-1')
    mocked.markdownFromDocSnapshot.mockClear()
    mocked.markdownFromDocSnapshot.mockResolvedValue({ file: '# title' })
    mocked.jobDocToSnapshot.mockClear()
    mocked.jobDocToSnapshot.mockReturnValue({})
    mocked.syncInlineRange.mockClear()
    mocked.inlineToDomRange.mockClear()
    mocked.inlineGetNativeRange.mockClear()
    mocked.inlineGetNativeRange.mockReturnValue(null)
    mocked.hostSelectionFind.mockClear()
    mocked.hostViewGetWidget.mockClear()
    document.querySelectorAll('affine-slash-menu').forEach((element) => element.remove())
  })

  it('sets doc before mounting the editor element', async () => {
    document.documentElement.style.removeProperty('--affine-background-overlay-panel-color')
    document.documentElement.style.removeProperty('--affine-background-primary-color')
    mocked.connectedDocs.length = 0
    if (!window.customElements.get('affine-page-root')) {
      window.customElements.define('affine-page-root', class extends HTMLElement {})
    }
    if (!window.customElements.get('affine-note')) {
      window.customElements.define('affine-note', class extends HTMLElement {})
    }
    if (!window.customElements.get('affine-surface')) {
      window.customElements.define('affine-surface', class extends HTMLElement {})
    }
    const appendSpy = vi.spyOn(HTMLElement.prototype, 'appendChild')
    appendSpy.mockImplementation(function appendChildPatched<T extends Node>(this: HTMLElement, node: T) {
      if (node instanceof mocked.MockAffineEditorContainer) {
        node.connectedCallback()
      }
      return node
    })

    const wrapper = mount(BlockSuiteMarkdownEditor, {
      props: {
        content: '# title',
        filename: 'README.md',
        readonly: true,
      },
    })

    await flushPromises()

    expect(wrapper.text()).not.toContain('BlockSuite 初始化失败')
    expect(window.customElements.get('editor-host')).toBeDefined()
    expect(window.customElements.get('affine-page-root')).toBeDefined()
    expect(window.customElements.get('affine-note')).toBeDefined()
    expect(window.customElements.get('affine-surface')).toBeDefined()
    expect(window.customElements.get('affine-slash-menu')).toBeDefined()
    expect(window.customElements.get('affine-slash-menu-widget')).toBeDefined()
    expect(window.customElements.get('inner-slash-menu')).toBeDefined()
    expect(window.customElements.get('icon-button')).toBeDefined()
    expect(document.documentElement.style.getPropertyValue('--affine-background-overlay-panel-color')).toBe(
      combinedLightCssVariables['--affine-background-overlay-panel-color'],
    )
    expect(document.documentElement.style.getPropertyValue('--affine-background-primary-color')).toBe(
      combinedLightCssVariables['--affine-background-primary-color'],
    )
    expect(mocked.blockEffects).toHaveBeenCalledTimes(1)
    expect(mocked.connectedDocs).toEqual(['doc-1'])
    expect(mocked.rootAddedOn).toHaveBeenCalledTimes(1)
    expect(mocked.blockUpdatedOn).toHaveBeenCalledTimes(1)

    wrapper.unmount()
    document.documentElement.style.removeProperty('--affine-background-overlay-panel-color')
    document.documentElement.style.removeProperty('--affine-background-primary-color')
    appendSpy.mockRestore()
  })

  it('hides the built-in doc title area', async () => {
    const appendSpy = vi.spyOn(HTMLElement.prototype, 'appendChild')
    appendSpy.mockImplementation(function appendChildPatched<T extends Node>(this: HTMLElement, node: T) {
      if (node instanceof mocked.MockAffineEditorContainer) {
        node.connectedCallback()
      }
      return nativeAppendChild.call(this, node)
    })

    const wrapper = mount(BlockSuiteMarkdownEditor, {
      props: {
        content: 'body',
        filename: 'USER.md',
        readonly: false,
      },
    })

    await flushPromises()

    expect(blockSuiteMarkdownEditorSource).toContain(".blocksuite-host :deep(doc-title)")
    expect(blockSuiteMarkdownEditorSource).toContain(".blocksuite-host :deep([data-block-is-title='true'])")
    expect(blockSuiteMarkdownEditorSource).toContain('display: none;')

    wrapper.unmount()
    appendSpy.mockRestore()
  })

  it('provides a positioned popup root for BlockSuite data-view menus', () => {
    expect(blockSuiteMarkdownEditorSource).toContain('class="blocksuite-host data-view-popup-container h-full w-full overflow-hidden"')
    expect(blockSuiteMarkdownEditorSource).toContain('.blocksuite-host :deep(editor-host)')
    expect(blockSuiteMarkdownEditorSource).toContain('position: relative;')
  })

  it('falls back to opening slash menu after slash input from the editor composed path', async () => {
    vi.useFakeTimers()
    const appendSpy = vi.spyOn(HTMLElement.prototype, 'appendChild')
    appendSpy.mockImplementation(function appendChildPatched<T extends Node>(this: HTMLElement, node: T) {
      if (node instanceof mocked.MockAffineEditorContainer) {
        node.connectedCallback()
      }
      return nativeAppendChild.call(this, node)
    })

    const wrapper = mount(BlockSuiteMarkdownEditor, {
      props: {
        content: '# title',
        filename: 'README.md',
        readonly: false,
      },
    })

    await flushPromises()

    const editorElement = wrapper.element.querySelector('affine-editor-container')
    expect(editorElement).toBeTruthy()
    const shadowTreeNode = document.createElement('span')

    const scheduleSlashMenuFallback = (wrapper.vm as unknown as {
      $: {
        setupState?: {
          scheduleSlashMenuFallback?: (event: InputEvent) => void
        }
      }
    }).$?.setupState?.scheduleSlashMenuFallback

    expect(typeof scheduleSlashMenuFallback).toBe('function')

    const inputEvent = new Event('input') as InputEvent
    Object.defineProperty(inputEvent, 'data', {
      value: '/',
    })
    Object.defineProperty(inputEvent, 'target', {
      value: shadowTreeNode,
    })
    Object.defineProperty(inputEvent, 'composedPath', {
      value: () => [shadowTreeNode, editorElement, wrapper.element, document.body, document, window],
    })
    scheduleSlashMenuFallback?.(inputEvent)

    await vi.advanceTimersByTimeAsync(260)

    expect(mocked.hostSelectionFind).toHaveBeenCalledWith('text')
    expect(mocked.hostViewGetWidget).toHaveBeenCalledWith('affine-slash-menu-widget', 'root-1')
    expect(mocked.slashHandleInput).toHaveBeenCalledWith(mocked.inlineEditor, true)

    wrapper.unmount()
    appendSpy.mockRestore()
    vi.useRealTimers()
  })

  it('falls back to opening slash menu after slash keydown from the editor composed path', async () => {
    vi.useFakeTimers()
    const appendSpy = vi.spyOn(HTMLElement.prototype, 'appendChild')
    appendSpy.mockImplementation(function appendChildPatched<T extends Node>(this: HTMLElement, node: T) {
      if (node instanceof mocked.MockAffineEditorContainer) {
        node.connectedCallback()
      }
      return nativeAppendChild.call(this, node)
    })

    const wrapper = mount(BlockSuiteMarkdownEditor, {
      props: {
        content: '# title',
        filename: 'README.md',
        readonly: false,
      },
    })

    await flushPromises()

    const editorElement = wrapper.element.querySelector('affine-editor-container')
    expect(editorElement).toBeTruthy()
    const shadowTreeNode = document.createElement('span')

    const scheduleSlashMenuFallback = (wrapper.vm as unknown as {
      $: {
        setupState?: {
          scheduleSlashMenuFallback?: (event: KeyboardEvent) => void
        }
      }
    }).$?.setupState?.scheduleSlashMenuFallback

    expect(typeof scheduleSlashMenuFallback).toBe('function')

    const keydownEvent = new KeyboardEvent('keydown', {
      key: '/',
      code: 'Slash',
    })
    Object.defineProperty(keydownEvent, 'target', {
      value: shadowTreeNode,
    })
    Object.defineProperty(keydownEvent, 'composedPath', {
      value: () => [shadowTreeNode, editorElement, wrapper.element, document.body, document, window],
    })
    scheduleSlashMenuFallback?.(keydownEvent)

    await vi.advanceTimersByTimeAsync(220)

    expect(mocked.hostSelectionFind).toHaveBeenCalledWith('text')
    expect(mocked.hostViewGetWidget).toHaveBeenCalledWith('affine-slash-menu-widget', 'root-1')
    expect(mocked.slashHandleInput).toHaveBeenCalledWith(mocked.inlineEditor, false)

    wrapper.unmount()
    appendSpy.mockRestore()
    vi.useRealTimers()
  })

  it('opens a slash menu element manually when the widget path stays silent', async () => {
    vi.useFakeTimers()
    const appendSpy = vi.spyOn(HTMLElement.prototype, 'appendChild')
    appendSpy.mockImplementation(function appendChildPatched<T extends Node>(this: HTMLElement, node: T) {
      if (node instanceof mocked.MockAffineEditorContainer) {
        node.connectedCallback()
      }
      return nativeAppendChild.call(this, node)
    })

    const wrapper = mount(BlockSuiteMarkdownEditor, {
      props: {
        content: '# title',
        filename: 'README.md',
        readonly: false,
      },
    })

    await flushPromises()

    const editorElement = wrapper.element.querySelector('affine-editor-container')
    expect(editorElement).toBeTruthy()
    const shadowTreeNode = document.createElement('span')

    const scheduleSlashMenuFallback = (wrapper.vm as unknown as {
      $: {
        setupState?: {
          scheduleSlashMenuFallback?: (event: InputEvent) => void
        }
      }
    }).$?.setupState?.scheduleSlashMenuFallback

    const inputEvent = new Event('input') as InputEvent
    Object.defineProperty(inputEvent, 'data', {
      value: '/',
    })
    Object.defineProperty(inputEvent, 'target', {
      value: shadowTreeNode,
    })
    Object.defineProperty(inputEvent, 'composedPath', {
      value: () => [shadowTreeNode, editorElement, wrapper.element, document.body, document, window],
    })
    scheduleSlashMenuFallback?.(inputEvent)

    await vi.advanceTimersByTimeAsync(280)

    expect(mocked.syncInlineRange).toHaveBeenCalledWith({ index: 1, length: 0 })
    expect(document.querySelector('affine-slash-menu')).toBeTruthy()

    wrapper.unmount()
    appendSpy.mockRestore()
    vi.useRealTimers()
  })

  it('does not add a duplicate slash menu when the official widget already rendered one', async () => {
    vi.useFakeTimers()
    mocked.slashHandleInput.mockImplementationOnce(() => {
      const ctor = window.customElements.get('affine-slash-menu')
      if (!ctor) {
        throw new Error('missing slash menu constructor')
      }
      const slashMenu = new ctor() as HTMLElement & {
        updatePosition: (position: { x: string; y: string; height: number }) => void
      }
      document.body.appendChild(slashMenu)
      slashMenu.updatePosition({ x: '16px', y: '24px', height: 300 })
    })

    const appendSpy = vi.spyOn(HTMLElement.prototype, 'appendChild')
    appendSpy.mockImplementation(function appendChildPatched<T extends Node>(this: HTMLElement, node: T) {
      if (node instanceof mocked.MockAffineEditorContainer) {
        node.connectedCallback()
      }
      return nativeAppendChild.call(this, node)
    })

    const wrapper = mount(BlockSuiteMarkdownEditor, {
      props: {
        content: '# title',
        filename: 'README.md',
        readonly: false,
      },
    })

    await flushPromises()

    const editorElement = wrapper.element.querySelector('affine-editor-container')
    expect(editorElement).toBeTruthy()
    const shadowTreeNode = document.createElement('span')

    const scheduleSlashMenuFallback = (wrapper.vm as unknown as {
      $: {
        setupState?: {
          scheduleSlashMenuFallback?: (event: InputEvent) => void
        }
      }
    }).$?.setupState?.scheduleSlashMenuFallback

    const inputEvent = new Event('input') as InputEvent
    Object.defineProperty(inputEvent, 'data', {
      value: '/',
    })
    Object.defineProperty(inputEvent, 'target', {
      value: shadowTreeNode,
    })
    Object.defineProperty(inputEvent, 'composedPath', {
      value: () => [shadowTreeNode, editorElement, wrapper.element, document.body, document, window],
    })
    scheduleSlashMenuFallback?.(inputEvent)

    await vi.advanceTimersByTimeAsync(280)

    expect(document.querySelectorAll('affine-slash-menu')).toHaveLength(1)

    wrapper.unmount()
    appendSpy.mockRestore()
    mocked.slashHandleInput.mockReset()
    vi.useRealTimers()
  })

  it('does not serialize the root page title back into exported markdown', async () => {
    const appendSpy = vi.spyOn(HTMLElement.prototype, 'appendChild')
    appendSpy.mockImplementation(function appendChildPatched<T extends Node>(this: HTMLElement, node: T) {
      if (node instanceof mocked.MockAffineEditorContainer) {
        node.connectedCallback()
      }
      return nativeAppendChild.call(this, node)
    })

    mocked.jobDocToSnapshot.mockReturnValue({
      blocks: {
        props: {
          title: {
            '$blocksuite:internal:text$': true,
            delta: [{ insert: 'Header' }],
          },
        },
      },
    })
    mocked.markdownFromDocSnapshot.mockImplementation(async (payload?: unknown) => {
      const title = (payload as {
        snapshot?: {
          blocks?: {
            props?: {
              title?: {
                delta?: Array<unknown>
              }
            }
          }
        }
      })?.snapshot?.blocks?.props?.title

      return {
        file: Array.isArray(title?.delta) && title.delta.length > 0 ? '# Header\n\nbody' : 'body',
      }
    })

    const wrapper = mount(BlockSuiteMarkdownEditor, {
      props: {
        content: 'body',
        filename: 'README.md',
        readonly: false,
      },
    })

    await flushPromises()

    const content = await (wrapper.vm as unknown as { getContent: () => Promise<string> }).getContent()

    expect(content).toBe('body')
    expect(mocked.markdownFromDocSnapshot).toHaveBeenCalledTimes(1)
    expect(mocked.markdownFromDocSnapshot).toHaveBeenCalledWith({
      snapshot: {
        blocks: {
          props: {
            title: {
              '$blocksuite:internal:text$': true,
              delta: [],
            },
          },
        },
      },
      assets: {},
    })

    wrapper.unmount()
    appendSpy.mockRestore()
  })
})
