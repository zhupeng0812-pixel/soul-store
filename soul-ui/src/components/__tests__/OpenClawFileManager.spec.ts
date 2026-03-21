import { defineComponent, h, ref, watch } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import { NMessageProvider } from 'naive-ui'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import OpenClawFileManager from '../OpenClawFileManager.vue'

const mocks = vi.hoisted(() => ({
  listOpenClawFiles: vi.fn(),
  getOpenClawFile: vi.fn(),
  getOpenClawFileBlob: vi.fn(),
  putOpenClawFile: vi.fn(),
  createOpenClawDir: vi.fn(),
  renameOpenClawFile: vi.fn(),
  deleteOpenClawFile: vi.fn(),
  uploadOpenClawFile: vi.fn(),
}))

vi.mock('../../api/openclaw', () => ({
  listOpenClawFiles: mocks.listOpenClawFiles,
  getOpenClawFile: mocks.getOpenClawFile,
  getOpenClawFileBlob: mocks.getOpenClawFileBlob,
  putOpenClawFile: mocks.putOpenClawFile,
  createOpenClawDir: mocks.createOpenClawDir,
  renameOpenClawFile: mocks.renameOpenClawFile,
  deleteOpenClawFile: mocks.deleteOpenClawFile,
  uploadOpenClawFile: mocks.uploadOpenClawFile,
  OPENCLAW_LIST_ROOT_PATH: '.',
}))

const CodeMirrorEditorStub = defineComponent({
  name: 'CodeMirrorEditor',
  emits: ['change'],
  props: {
    content: {
      type: String,
      default: '',
    },
  },
  setup(props, { expose, emit }) {
    const currentContent = ref(props.content)
    watch(() => props.content, (value) => {
      currentContent.value = value
    })
    expose({
      getContent: () => currentContent.value,
      setContent: (value: string) => {
        currentContent.value = value
        emit('change', value)
      },
    })
    return () => h('div', { class: 'cm-stub' }, currentContent.value)
  },
})

const BlockSuiteMarkdownEditorStub = defineComponent({
  name: 'BlockSuiteMarkdownEditor',
  emits: ['change', 'dirty'],
  props: {
    content: {
      type: String,
      default: '',
    },
  },
  setup(props, { expose, emit }) {
    const currentContent = ref(props.content)
    watch(() => props.content, (value) => {
      currentContent.value = value
    })
    expose({
      getContent: async () => currentContent.value,
      setContent: async (value: string) => {
        currentContent.value = value
        emit('change', value)
      },
    })
    return () => h('div', { class: 'blocksuite-stub' }, currentContent.value)
  },
})

const TestShell = defineComponent({
  components: {
    NMessageProvider,
    OpenClawFileManager,
  },
  template: `
    <NMessageProvider>
      <OpenClawFileManager instance-id="inst-1" :show-toolbar="false" />
    </NMessageProvider>
  `,
})

const TestShellWithToolbar = defineComponent({
  components: {
    NMessageProvider,
    OpenClawFileManager,
  },
  template: `
    <NMessageProvider>
      <OpenClawFileManager instance-id="inst-1" />
    </NMessageProvider>
  `,
})

describe('OpenClawFileManager', () => {
  beforeEach(() => {
    mocks.listOpenClawFiles.mockReset()
    mocks.getOpenClawFile.mockReset()
    mocks.getOpenClawFileBlob.mockReset()
    mocks.putOpenClawFile.mockReset()
    mocks.createOpenClawDir.mockReset()
    mocks.renameOpenClawFile.mockReset()
    mocks.deleteOpenClawFile.mockReset()
    mocks.uploadOpenClawFile.mockReset()

    mocks.listOpenClawFiles.mockImplementation((_instanceId: string, path = '') => {
      if (path === '') return Promise.resolve({ entries: [] })
      if (path === '.') {
        return Promise.resolve({
          entries: [
            { name: 'workspace', path: 'workspace', is_dir: true },
          ],
        })
      }
      if (path === 'workspace') {
        return Promise.resolve({
          entries: [
            { name: 'SOUL.md', path: 'workspace/SOUL.md', is_dir: false, size: 128 },
          ],
        })
      }
      return Promise.resolve({ entries: [] })
    })

    mocks.getOpenClawFile
      .mockResolvedValueOnce('old content')
      .mockResolvedValueOnce('new content')
  })

  it('opens markdown files in edit mode and enables save only after changes', async () => {
    const wrapper = mount(TestShell, {
      global: {
        stubs: {
          CodeMirrorEditor: CodeMirrorEditorStub,
          BlockSuiteMarkdownEditor: BlockSuiteMarkdownEditorStub,
        },
      },
    })

    await flushPromises()
    await flushPromises()

    const uploadInput = wrapper.get('input[type="file"]')
    expect(uploadInput.attributes('style')).toContain('display: none')
    expect(uploadInput.attributes('aria-hidden')).toBe('true')

    const fileManager = wrapper.findComponent(OpenClawFileManager)
    const onSelect = (fileManager.vm as unknown as {
      $: { setupState?: { onSelect?: (keys: string[]) => void } }
    }).$?.setupState?.onSelect

    expect(typeof onSelect).toBe('function')
    onSelect?.(['workspace/SOUL.md'])
    await flushPromises()
    await flushPromises()

    expect(mocks.getOpenClawFile).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('old content')

    const setupState = (fileManager.vm as unknown as {
      $: {
        setupState?: {
          editingContent?: boolean
          hasUnsavedChanges?: boolean
        }
      }
    }).$?.setupState

    const findSaveButton = () => wrapper.findAll('button').find((btn) => btn.text() === '✓')
    const markdownEditor = wrapper.findComponent(BlockSuiteMarkdownEditorStub)

    expect(markdownEditor.exists()).toBe(true)
    expect(setupState?.editingContent).toBe(true)
    expect(setupState?.hasUnsavedChanges).toBe(false)
    expect(findSaveButton()?.attributes('disabled')).toBeDefined()

    markdownEditor.vm.$emit('dirty')
    await flushPromises()

    expect(setupState?.hasUnsavedChanges).toBe(true)
    expect(findSaveButton()?.attributes('disabled')).toBeUndefined()

    await (fileManager.vm as unknown as { refresh: () => Promise<void> }).refresh()
    await flushPromises()
    await flushPromises()

    expect(mocks.getOpenClawFile).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('new content')
    expect(setupState?.editingContent).toBe(true)
    expect(setupState?.hasUnsavedChanges).toBe(false)
    expect(findSaveButton()?.attributes('disabled')).toBeDefined()
  })

  it('supports collapsing and resizing the file tree', async () => {
    const wrapper = mount(TestShellWithToolbar, {
      global: {
        stubs: {
          CodeMirrorEditor: CodeMirrorEditorStub,
          BlockSuiteMarkdownEditor: BlockSuiteMarkdownEditorStub,
        },
      },
    })

    await flushPromises()
    await flushPromises()

    const fileManager = wrapper.findComponent(OpenClawFileManager)
    const setupState = (fileManager.vm as unknown as {
      $: {
        setupState?: {
          toggleFileTree?: () => void
        }
      }
    }).$?.setupState
    const treePane = () => wrapper.find('[data-tree-pane]')
    const resizer = () => wrapper.find('[data-tree-resizer]')

    expect(treePane().exists()).toBe(false)
    expect(resizer().exists()).toBe(false)
    expect(typeof setupState?.toggleFileTree).toBe('function')

    setupState?.toggleFileTree?.()
    await flushPromises()

    expect(treePane().exists()).toBe(true)
    expect(treePane().attributes('style')).toContain('width: 220px')
    expect(resizer().exists()).toBe(true)

    await resizer().trigger('mousedown', { clientX: 220 })
    window.dispatchEvent(new MouseEvent('mousemove', { clientX: 320 }))
    window.dispatchEvent(new MouseEvent('mouseup'))
    await flushPromises()

    expect(treePane().attributes('style')).toContain('width: 320px')

    setupState?.toggleFileTree?.()
    await flushPromises()

    expect(treePane().exists()).toBe(false)
    expect(resizer().exists()).toBe(false)

    setupState?.toggleFileTree?.()
    await flushPromises()

    expect(treePane().exists()).toBe(true)
    expect(treePane().attributes('style')).toContain('width: 320px')
    expect(resizer().exists()).toBe(true)
  })

  it('opens a quick file tree popover from the file title when the main tree is collapsed', async () => {
    mocks.listOpenClawFiles.mockImplementation((_instanceId: string, path = '') => {
      if (path === '') return Promise.resolve({ entries: [] })
      if (path === '.') {
        return Promise.resolve({
          entries: [
            { name: 'workspace', path: 'workspace', is_dir: true },
          ],
        })
      }
      if (path === 'workspace') {
        return Promise.resolve({
          entries: [
            { name: 'SOUL.md', path: 'workspace/SOUL.md', is_dir: false, size: 128 },
            { name: 'USER.md', path: 'workspace/USER.md', is_dir: false, size: 96 },
          ],
        })
      }
      return Promise.resolve({ entries: [] })
    })

    mocks.getOpenClawFile.mockReset()
    mocks.getOpenClawFile.mockImplementation((_instanceId: string, path: string) => {
      if (path === 'workspace/USER.md') return Promise.resolve('user content')
      return Promise.resolve('soul content')
    })

    const wrapper = mount(TestShellWithToolbar, {
      attachTo: document.body,
      global: {
        stubs: {
          CodeMirrorEditor: CodeMirrorEditorStub,
          BlockSuiteMarkdownEditor: BlockSuiteMarkdownEditorStub,
        },
      },
    })

    await flushPromises()
    await flushPromises()

    const fileManager = wrapper.findComponent(OpenClawFileManager)
  const setupState = (fileManager.vm as unknown as {
      $: {
        setupState?: {
          onSelect?: (keys: string[]) => void
          onExpand?: (keys: string[]) => void
          toggleFileTree?: () => void
        }
      }
    }).$?.setupState

    expect(wrapper.find('[data-tree-pane]').exists()).toBe(false)

    if (setupState?.onSelect) {
      await setupState.onSelect(['workspace/SOUL.md'])
    }
    await flushPromises()
    await flushPromises()

    expect(wrapper.text()).toContain('soul content')

    const quickSwitchTrigger = wrapper.get('button[title="workspace/SOUL.md"]')
    await quickSwitchTrigger.trigger('click')
    await flushPromises()

    expect(document.body.querySelector('[data-quick-file-tree-scroller]')).toBeTruthy()
    if (setupState?.onExpand) {
      setupState.onExpand(['__root__', 'workspace'])
    }
    await flushPromises()
    expect(document.body.textContent).toContain('USER.md')

    if (setupState?.onSelect) {
      await setupState.onSelect(['workspace/USER.md'])
    }
    await flushPromises()
    await flushPromises()
    expect(mocks.getOpenClawFile.mock.calls.some((call) => call[1] === 'workspace/USER.md')).toBe(true)
    expect(wrapper.text()).toContain('user content')

    wrapper.unmount()
  })

  it('keeps root selected by default and keeps the path toolbar visible', async () => {
    const wrapper = mount(TestShell, {
      global: {
        stubs: {
          CodeMirrorEditor: CodeMirrorEditorStub,
          BlockSuiteMarkdownEditor: BlockSuiteMarkdownEditorStub,
        },
      },
    })

    await flushPromises()
    await flushPromises()

    const fileManager = wrapper.findComponent(OpenClawFileManager)
    const setupState = (fileManager.vm as unknown as {
      $: {
        setupState?: {
          selectedKeys?: string[]
        }
      }
    }).$?.setupState

    const titleButton = wrapper.find('button.file-path-trigger')
    expect(titleButton.exists()).toBe(true)
    expect(titleButton.attributes('title')).toBe('/')
    expect(setupState?.selectedKeys?.[0]).toBe('__root__')
    expect(wrapper.text()).toContain('根目录')

    wrapper.unmount()
  })

  it('supports quick file tree popover when a directory is selected', async () => {
    mocks.listOpenClawFiles.mockImplementation((_instanceId: string, path = '') => {
      if (path === '') return Promise.resolve({ entries: [] })
      if (path === '.') {
        return Promise.resolve({
          entries: [
            { name: 'workspace', path: 'workspace', is_dir: true },
          ],
        })
      }
      if (path === 'workspace') {
        return Promise.resolve({
          entries: [
            { name: 'docs', path: 'workspace/docs', is_dir: true },
            { name: 'SOUL.md', path: 'workspace/SOUL.md', is_dir: false, size: 128 },
            { name: 'USER.md', path: 'workspace/USER.md', is_dir: false, size: 96 },
          ],
        })
      }
      if (path === 'workspace/docs') {
        return Promise.resolve({
          entries: [
            { name: 'README.md', path: 'workspace/docs/README.md', is_dir: false, size: 64 },
          ],
        })
      }
      return Promise.resolve({ entries: [] })
    })

    const wrapper = mount(TestShellWithToolbar, {
      attachTo: document.body,
      global: {
        stubs: {
          CodeMirrorEditor: CodeMirrorEditorStub,
          BlockSuiteMarkdownEditor: BlockSuiteMarkdownEditorStub,
        },
      },
    })

    await flushPromises()
    await flushPromises()

    const fileManager = wrapper.findComponent(OpenClawFileManager)
    const setupState = (fileManager.vm as unknown as {
      $: {
        setupState?: {
          onSelect?: (keys: string[]) => void
          onExpand?: (keys: string[]) => void
        }
      }
    }).$?.setupState

    if (setupState?.onSelect) {
      await setupState.onSelect(['workspace/docs'])
    }
    await flushPromises()

    const titleButton = wrapper.get('button.file-path-trigger')
    expect(titleButton.attributes('title')).toBe('workspace/docs')

    await titleButton.trigger('click')
    await flushPromises()
    expect(document.body.querySelector('[data-quick-file-tree-scroller]')).toBeTruthy()
    expect(document.body.textContent).toContain('workspace')

    if (setupState?.onExpand) {
      setupState.onExpand(['__root__', 'workspace', 'workspace/docs'])
    }
    await flushPromises()
    expect(mocks.listOpenClawFiles).toHaveBeenCalledWith('inst-1', 'workspace/docs')
    await flushPromises()
    const readmeNodeLabel = Array.from(document.body.querySelectorAll('*')).find(
      (element) => element.textContent?.trim() === 'README.md',
    )
    expect(readmeNodeLabel).toBeTruthy()

    wrapper.unmount()
  })
})
