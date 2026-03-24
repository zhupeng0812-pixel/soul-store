import { defineComponent, ref } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory, RouterView } from 'vue-router'
import { createPinia, setActivePinia } from 'pinia'
import { NMessageProvider } from 'naive-ui'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ChatView from '../ChatView.vue'
import { useAuthStore } from '../../../stores/auth'
import type { ChatMessageResponse, ChatSessionResponse, OpenClawInstanceResponse, UserInfo } from '../../../types'

const mocks = vi.hoisted(() => ({
  sendChatMessage: vi.fn(),
  listChatMessages: vi.fn(),
  listChatSessions: vi.fn(),
  openChatStream: vi.fn<(instanceId: string, sessionKey: string, handlers: unknown) => () => void>(() => vi.fn()),
  deleteChatSession: vi.fn(),
  updateChatSessionTitle: vi.fn(),
  uploadOpenClawFile: vi.fn(),
  getOpenClawInstance: vi.fn(),
  toggleFileTree: vi.fn(),
}))
const responsiveWidth = ref(1440)
const responsiveIsMobile = ref(false)
const responsiveIsTablet = ref(false)

vi.mock('../../../api/chat', () => ({
  sendChatMessage: mocks.sendChatMessage,
  listChatMessages: mocks.listChatMessages,
  listChatSessions: mocks.listChatSessions,
  openChatStream: mocks.openChatStream,
  deleteChatSession: mocks.deleteChatSession,
  updateChatSessionTitle: mocks.updateChatSessionTitle,
}))

vi.mock('../../../api/openclaw', () => ({
  uploadOpenClawFile: mocks.uploadOpenClawFile,
  getOpenClawInstance: mocks.getOpenClawInstance,
}))

vi.mock('../../../composables/useResponsive', () => ({
  useResponsive: () => ({
    isMobile: responsiveIsMobile,
    isTablet: responsiveIsTablet,
    width: responsiveWidth,
  }),
}))

vi.mock('../../../utils/permission', () => ({
  isAdmin: () => false,
}))

const SlotStub = defineComponent({
  template: '<div><slot name="trigger" /><slot /></div>',
})

const ScrollbarStub = defineComponent({
  setup(_props, { slots, expose }) {
    expose({ scrollTo: vi.fn() })
    return () => slots.default?.()
  },
})

const OpenClawFileManagerStub = defineComponent({
  name: 'OpenClawFileManager',
  setup(_props, { expose }) {
    expose({
      agentOnline: true,
      loadingFiles: false,
      loadRoots: vi.fn(),
      refresh: vi.fn(),
      startCreateDir: vi.fn(),
      triggerUpload: vi.fn(),
      toggleFileTree: mocks.toggleFileTree,
    })
    return () => null
  },
})

const TestShell = defineComponent({
  components: {
    NMessageProvider,
    RouterView,
  },
  template: `
    <NMessageProvider>
      <RouterView />
    </NMessageProvider>
  `,
})

function makeMessage(sessionKey: string, index: number): ChatMessageResponse {
  const padded = String(index).padStart(3, '0')
  return {
    id: `${sessionKey}-${padded}`,
    instance_id: 'inst-1',
    session_key: sessionKey,
    role: index % 2 === 0 ? 'assistant' : 'user',
    content: `${sessionKey}-message-${padded}`,
    metadata_json: null,
    run_id: null,
    parent_message_id: null,
    created_at: `2026-03-12T00:00:${String(index).padStart(2, '0')}Z`,
    attachments: [],
  }
}

function makeSession(sessionKey: string, title: string, messageCount: number): ChatSessionResponse {
  return {
    session_key: sessionKey,
    instance_id: 'inst-1',
    owner_id: null,
    model: null,
    message_count: messageCount,
    last_message_at: '2026-03-12T00:10:00Z',
    first_message: title,
    title,
    total_tokens: 0,
  }
}

function latestPage(messages: ChatMessageResponse[], limit = 50): ChatMessageResponse[] {
  return messages.slice(-limit)
}

function olderPage(messages: ChatMessageResponse[], beforeId: string, limit = 50): ChatMessageResponse[] {
  const beforeIndex = messages.findIndex((message) => message.id === beforeId)
  if (beforeIndex <= 0) return []
  return messages.slice(Math.max(0, beforeIndex - limit), beforeIndex)
}

async function mountChatView() {
  const pinia = createPinia()
  setActivePinia(pinia)
  const auth = useAuthStore()
  auth.user = {
    id: 'user-1',
    username: 'tester',
    display_name: 'Tester',
    email: null,
    type: 'normal',
    org_id: null,
    department_ids: [],
    role_ids: [],
  } as UserInfo

  const router = createRouter({
    history: createMemoryHistory(),
    routes: [
      {
        path: '/chat/:instanceId',
        component: ChatView,
      },
    ],
  })

  await router.push('/chat/inst-1')
  await router.isReady()

  const wrapper = mount(TestShell, {
    global: {
      plugins: [pinia, router],
      stubs: {
        BreadcrumbNav: { template: '<div />' },
        OpenClawFileManager: OpenClawFileManagerStub,
        ChatFileCard: { template: '<div />' },
        NScrollbar: ScrollbarStub,
        NDrawer: SlotStub,
        NDrawerContent: SlotStub,
        NDropdown: SlotStub,
        NTooltip: SlotStub,
        NPopconfirm: SlotStub,
        NSpin: SlotStub,
        NEmpty: SlotStub,
        NSpace: SlotStub,
        NTag: SlotStub,
        transition: false,
      },
    },
  })

  await flushPromises()
  await flushPromises()
  return wrapper
}

describe('ChatView', () => {
  const sessionAMessages = Array.from({ length: 100 }, (_, index) => makeMessage('session-a', index + 1))
  const sessionBMessages = Array.from({ length: 3 }, (_, index) => makeMessage('session-b', index + 1))

  beforeEach(() => {
    mocks.sendChatMessage.mockReset()
    mocks.listChatMessages.mockReset()
    mocks.listChatSessions.mockReset()
    mocks.openChatStream.mockReset()
    mocks.deleteChatSession.mockReset()
    mocks.updateChatSessionTitle.mockReset()
    mocks.uploadOpenClawFile.mockReset()
    mocks.getOpenClawInstance.mockReset()
    mocks.toggleFileTree.mockReset()
    responsiveIsMobile.value = false
    responsiveIsTablet.value = false
    responsiveWidth.value = 1440

    vi.stubGlobal('ResizeObserver', class {
      observe() {}
      unobserve() {}
      disconnect() {}
    })
    vi.stubGlobal('IntersectionObserver', class {
      observe() {}
      unobserve() {}
      disconnect() {}
    })
    vi.stubGlobal('matchMedia', vi.fn(() => ({
      matches: false,
      media: '',
      onchange: null,
      addListener: vi.fn(),
      removeListener: vi.fn(),
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      dispatchEvent: vi.fn(),
    })))
    Object.defineProperty(window.navigator, 'clipboard', {
      value: { writeText: vi.fn().mockResolvedValue(undefined) },
      configurable: true,
    })
    Element.prototype.scrollIntoView = vi.fn()

    mocks.getOpenClawInstance.mockResolvedValue({
      id: 'inst-1',
      name: 'Instance One',
      bridge_connected: true,
    } as OpenClawInstanceResponse)

    mocks.listChatSessions.mockResolvedValue([
      makeSession('session-a', 'Alpha', sessionAMessages.length),
      makeSession('session-b', 'Beta', sessionBMessages.length),
    ])

    mocks.listChatMessages.mockImplementation((params: { session_key: string; limit?: number; before_id?: string; after_id?: string }) => {
      const limit = params.limit ?? 50
      const source = params.session_key === 'session-a' ? sessionAMessages : sessionBMessages
      if (params.after_id) {
        const afterIndex = source.findIndex((message) => message.id === params.after_id)
        return Promise.resolve(afterIndex >= 0 ? source.slice(afterIndex + 1, afterIndex + 1 + limit) : [])
      }
      if (params.before_id) {
        return Promise.resolve(olderPage(source, params.before_id, limit))
      }
      return Promise.resolve(latestPage(source, limit))
    })

    mocks.openChatStream.mockReturnValue(vi.fn())
  })

  it('loads the newest page for a session and paginates older history with before_id after switching sessions', async () => {
    const wrapper = await mountChatView()
    const chatView = wrapper.findComponent(ChatView)
    const setupState = (chatView.vm as unknown as {
      $: {
        setupState?: {
          selectSession?: (sessionKey: string) => void
        }
      }
    }).$?.setupState

    expect(mocks.listChatMessages).toHaveBeenCalledWith(
      expect.objectContaining({
        instance_id: 'inst-1',
        session_key: 'session-a',
        limit: 50,
      }),
    )
    expect(wrapper.text()).toContain('session-a-message-100')
    expect(wrapper.text()).not.toContain('session-a-message-001')

    const olderButton = wrapper.findAll('button').find((button) => button.text().includes('加载更早消息'))
    expect(olderButton).toBeTruthy()
    await olderButton!.trigger('click')
    await flushPromises()

    expect(mocks.listChatMessages).toHaveBeenCalledWith(
      expect.objectContaining({
        instance_id: 'inst-1',
        session_key: 'session-a',
        limit: 50,
        before_id: 'session-a-051',
      }),
    )
    expect(wrapper.text()).toContain('session-a-message-001')

    expect(typeof setupState?.selectSession).toBe('function')
    setupState?.selectSession?.('session-b')
    await flushPromises()
    await flushPromises()

    expect(mocks.listChatMessages).toHaveBeenCalledWith(
      expect.objectContaining({
        instance_id: 'inst-1',
        session_key: 'session-b',
        limit: 50,
      }),
    )
    expect(wrapper.text()).toContain('session-b-message-003')
    expect(wrapper.text()).not.toContain('session-a-message-100')
  })

  it('does not send on Enter while IME composition is active', async () => {
    mocks.sendChatMessage.mockResolvedValue({
      message_id: 'msg-new',
      session_key: 'session-a',
    })

    const wrapper = await mountChatView()
    const textarea = wrapper.find('textarea')
    expect(textarea.exists()).toBe(true)

    await textarea.setValue('你好')
    await textarea.trigger('compositionstart')
    await textarea.trigger('keydown', { key: 'Enter', isComposing: true })
    await flushPromises()

    expect(mocks.sendChatMessage).not.toHaveBeenCalled()

    await textarea.trigger('compositionend')
    await textarea.trigger('keydown', { key: 'Enter' })
    await flushPromises()

    expect(mocks.sendChatMessage).toHaveBeenCalledWith(
      expect.objectContaining({
        instance_id: 'inst-1',
        message: '你好',
        session_key: 'session-a',
      }),
    )
  })

  it('shows blockers when a local manual instance is not ready for chat', async () => {
    mocks.getOpenClawInstance.mockResolvedValue({
      id: 'inst-1',
      name: 'Instance One',
      source: 'local_manual',
      bridge_connected: true,
      chat_ready: false,
      chat_ready_blockers: ['soul_not_synced'],
    } as OpenClawInstanceResponse)

    const wrapper = await mountChatView()

    expect(wrapper.text()).toContain('Soul 尚未完成首次同步')
    expect(wrapper.find('textarea').attributes('disabled')).toBeDefined()
  })

  it('supports selecting messages in share mode and copying them to clipboard', async () => {
    const clipboardWriteText = vi.fn().mockResolvedValue(undefined)
    Object.defineProperty(window.navigator, 'clipboard', {
      value: { writeText: clipboardWriteText },
      configurable: true,
    })

    const wrapper = await mountChatView()

    const shareButton = wrapper.findAll('button').find((button) => button.text().includes('分享'))
    expect(shareButton).toBeTruthy()
    await shareButton!.trigger('click')
    await flushPromises()

    const selectableCards = wrapper.findAll('[data-share-mode="true"]')
    expect(selectableCards.length).toBeGreaterThan(0)
    await selectableCards[0]!.trigger('click')
    await flushPromises()

    const selectButtons = wrapper.findAll('[aria-pressed]')
    expect(selectButtons[0]?.attributes('aria-pressed')).toBe('true')

    const copyButton = wrapper.findAll('button').find((button) => button.text().includes('复制到剪贴板'))
    expect(copyButton).toBeTruthy()
    await copyButton!.trigger('click')
    await flushPromises()

    expect(clipboardWriteText).toHaveBeenCalledTimes(1)
    expect(clipboardWriteText.mock.calls[0]?.[0]).not.toContain('聊天分享：Instance One')
    expect(clipboardWriteText.mock.calls[0]?.[0]).not.toContain('导出时间：')
    expect(clipboardWriteText.mock.calls[0]?.[0]).not.toContain('00:00:')
    expect(clipboardWriteText.mock.calls[0]?.[0]).not.toContain('**用户**')
    expect(clipboardWriteText.mock.calls[0]?.[0]).toContain('session-a-message-051')
  })

  it('enters session edit mode when clicking the rename action', async () => {
    const wrapper = await mountChatView()
    const chatView = wrapper.findComponent(ChatView)
    const setupState = (chatView.vm as unknown as {
      $: {
        setupState?: {
          splitLayout?: boolean
          toggleSplitLayout?: () => void
        }
      }
    }).$?.setupState
    const chatVm = chatView.vm as unknown as { editingSessionKey: string | null }

    if (setupState?.splitLayout) {
      setupState.toggleSplitLayout?.()
      await flushPromises()
    }

    const editButton = wrapper.findAll('button[title="编辑标题"]')[0]
    expect(editButton).toBeTruthy()
    await editButton!.trigger('click')
    await flushPromises()

    expect(chatVm.editingSessionKey).toBe('session-a')
  })

  it('ignores session-row selection when the click comes from an action target', async () => {
    const wrapper = await mountChatView()
    const chatView = wrapper.findComponent(ChatView)
    const setupState = (chatView.vm as unknown as {
      $: {
        setupState?: {
          currentSessionKey?: string | null
          handleSessionItemClick?: (sessionKey: string, event: MouseEvent) => void
        }
      }
    }).$?.setupState

    expect(typeof setupState?.handleSessionItemClick).toBe('function')
    expect(setupState?.currentSessionKey).toBe('session-a')

    const actionTarget = document.createElement('button')
    actionTarget.setAttribute('data-chat-session-action', '')
    const actionEvent = new MouseEvent('click', { bubbles: true })
    Object.defineProperty(actionEvent, 'target', {
      configurable: true,
      value: actionTarget,
    })

    setupState?.handleSessionItemClick?.('session-b', actionEvent)
    await flushPromises()

    expect(setupState?.currentSessionKey).toBe('session-a')
  })

  it('defaults to split layout on desktop widths', async () => {
    const wrapper = await mountChatView()
    const chatView = wrapper.findComponent(ChatView)
    const setupState = (chatView.vm as unknown as {
      $: {
        setupState?: {
          splitLayout?: boolean
        }
      }
    }).$?.setupState

    expect(setupState?.splitLayout).toBe(true)
    expect(wrapper.find('.chat-split-file').exists()).toBe(true)
  })

  it('shows a file tree toggle button in split file manager mode when the embedded toolbar is hidden', async () => {
    const wrapper = await mountChatView()

    const chatView = wrapper.findComponent(ChatView)
    const toggleSplitLayout = (chatView.vm as unknown as {
      $: {
        setupState?: {
          splitLayout?: boolean
          toggleSplitLayout?: () => void
        }
      }
    }).$?.setupState

    expect(typeof toggleSplitLayout?.toggleSplitLayout).toBe('function')
    if (!toggleSplitLayout?.splitLayout) {
      toggleSplitLayout?.toggleSplitLayout?.()
      await flushPromises()
    }

    const treeToggleButton = wrapper.findAll('button').find((button) => button.text().includes('收起文件树'))
    expect(treeToggleButton).toBeTruthy()

    await treeToggleButton!.trigger('click')
    await flushPromises()

    expect(mocks.toggleFileTree).toHaveBeenCalledTimes(1)
    expect(wrapper.findAll('button').some((button) => button.text().includes('展开文件树'))).toBe(true)
  })

  it('sends runtime observability controls and renders runtime events', async () => {
    let streamHandlers: Record<string, (...args: unknown[]) => void> | null = null
    const longArgs = '{"path":"MEMORY.md","content":"' + 'x'.repeat(240) + '"}'
    mocks.openChatStream.mockImplementation((_instanceId: string, _sessionKey: string, handlers: unknown) => {
      streamHandlers = handlers as Record<string, (...args: unknown[]) => void>
      return vi.fn()
    })
    mocks.sendChatMessage.mockResolvedValue({
      message_id: 'msg-runtime',
      session_key: 'session-a',
    })

    const wrapper = await mountChatView()

    await wrapper.get('[data-testid="chat-thinking-input"]').setValue('high')
    await wrapper.get('[data-testid="chat-reasoning-select"]').setValue('stream')
    await wrapper.get('[data-testid="chat-verbose-select"]').setValue('full')

    const textarea = wrapper.get('textarea')
    await textarea.setValue('请先读文件再回答')
    await textarea.trigger('keydown', { key: 'Enter' })
    await flushPromises()

    expect(mocks.sendChatMessage).toHaveBeenCalledWith(
      expect.objectContaining({
        instance_id: 'inst-1',
        message: '请先读文件再回答',
        session_key: 'session-a',
        thinking: 'high',
        reasoning_level: 'stream',
        verbose_level: 'full',
      }),
    )

    expect(streamHandlers).toBeTruthy()
    streamHandlers!.onStatus?.({
      phase: 'start',
      source: 'lifecycle',
      runId: 'run-1',
    })
    streamHandlers!.onTool?.({
      runId: 'run-1',
      toolCallId: 'tool-1',
      toolName: 'read',
      phase: 'start',
      argsSummary: longArgs,
    })
    streamHandlers!.onReasoning?.({
      runId: 'run-1',
      phase: 'delta',
      text: '先整理上下文',
      delta: '先整理上下文',
    })
    streamHandlers!.onTool?.({
      runId: 'run-1',
      toolCallId: 'tool-1',
      toolName: 'read',
      phase: 'result',
      resultSummary: 'done',
    })
    streamHandlers!.onMessage?.('最终答案', { runId: 'run-1' })
    await flushPromises()

    const runtimePanel = wrapper.get('[data-testid="chat-runtime-panel"]')
    expect(runtimePanel.text()).toContain('运行过程')
    expect(runtimePanel.text()).toContain('工具调用')
    expect(runtimePanel.text()).toContain('read')
    expect(runtimePanel.text()).toContain('MEMORY.md')
    expect(runtimePanel.text()).toContain('done')
    expect(runtimePanel.text()).toContain('先整理上下文')
    expect(runtimePanel.text()).toContain('展开')

    await runtimePanel.get('button.runtime-tool-toggle').trigger('click')
    await flushPromises()
    expect(wrapper.get('[data-testid="chat-runtime-panel"]').text()).toContain('收起')

    const runtimeToggle = wrapper.get('[data-testid="chat-runtime-toggle"]')
    await runtimeToggle.trigger('click')
    await flushPromises()
    await flushPromises()
    expect(wrapper.find('[data-testid="chat-runtime-panel"]').exists()).toBe(false)

    await runtimeToggle.trigger('click')
    await flushPromises()
    await flushPromises()
    expect(wrapper.get('[data-testid="chat-runtime-panel"]').text()).toContain('运行过程')
  })
})
