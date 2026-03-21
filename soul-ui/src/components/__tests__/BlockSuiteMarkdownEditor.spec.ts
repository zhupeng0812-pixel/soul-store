import { mount, flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'
import { combinedLightCssVariables } from '@toeverything/theme'
import BlockSuiteMarkdownEditor from '../BlockSuiteMarkdownEditor.vue'

const mocked = vi.hoisted(() => {
  const rootAddedOn = vi.fn()
  const blockUpdatedOn = vi.fn(() => ({ dispose: vi.fn() }))
  const mockDoc = {
    id: 'doc-1',
    root: { id: 'root-1' },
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

  class MockAffineEditorContainer extends HTMLElement {
    doc: typeof mockDoc | undefined
    mode = 'page'
    pageSpecs: unknown[] = []
    autofocus = false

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
  })

  return {
    rootAddedOn,
    blockUpdatedOn,
    mockDoc,
    collectionGetDoc,
    collectionDispose,
    connectedDocs,
    blockEffects,
    MockAffineEditorContainer,
  }
})

vi.mock('@blocksuite/blocks', () => ({
  MarkdownAdapter: class {
    fromDocSnapshot() {
      return Promise.resolve({ file: '# title' })
    }
  },
  MarkdownTransformer: {
    importMarkdownToDoc: vi.fn(async () => 'doc-1'),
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
      return {}
    }
  },
}))

describe('BlockSuiteMarkdownEditor', () => {
  it('sets doc before mounting the editor element', async () => {
    document.documentElement.style.removeProperty('--affine-background-overlay-panel-color')
    document.documentElement.style.removeProperty('--affine-background-primary-color')
    mocked.connectedDocs.length = 0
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
})
