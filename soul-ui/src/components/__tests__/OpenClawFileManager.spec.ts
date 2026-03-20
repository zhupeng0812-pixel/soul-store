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
  props: {
    content: {
      type: String,
      default: '',
    },
  },
  setup(props, { expose }) {
    const currentContent = ref(props.content)
    watch(() => props.content, (value) => {
      currentContent.value = value
    })
    expose({
      getContent: () => currentContent.value,
      setContent: (value: string) => {
        currentContent.value = value
      },
    })
    return () => h('div', { class: 'cm-stub' }, currentContent.value)
  },
})

const BlockSuiteMarkdownEditorStub = defineComponent({
  name: 'BlockSuiteMarkdownEditor',
  props: {
    content: {
      type: String,
      default: '',
    },
  },
  setup(props, { expose }) {
    const currentContent = ref(props.content)
    watch(() => props.content, (value) => {
      currentContent.value = value
    })
    expose({
      getContent: async () => currentContent.value,
      setContent: async (value: string) => {
        currentContent.value = value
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

  it('refresh invalidates cached preview content and reloads the selected file', async () => {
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

    await (fileManager.vm as unknown as { refresh: () => Promise<void> }).refresh()
    await flushPromises()
    await flushPromises()

    expect(mocks.getOpenClawFile).toHaveBeenCalledTimes(2)
    expect(wrapper.text()).toContain('new content')
  })
})
