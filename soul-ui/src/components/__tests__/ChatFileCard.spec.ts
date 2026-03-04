import { describe, it, expect, vi, beforeEach } from 'vitest'
import { nextTick } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import ChatFileCard from '../chat/ChatFileCard.vue'
import type { ChatAttachment } from '../../types'

vi.mock('../../api/client', () => ({
  apiClient: {
    defaults: {
      baseURL: 'http://127.0.0.1:8000',
      headers: { common: { Authorization: 'Bearer test-token' } },
    },
  },
}))

// mock global fetch：模拟带鉴权的图片请求返回成功 Blob
const mockBlob = new Blob(['fake-image-data'], { type: 'image/png' })
const mockBlobUrl = 'blob:http://localhost/mock-uuid'

function makeImageResponse(overrides: Partial<{ ok: boolean; contentType: string; blob: Blob }> = {}) {
  const { ok = true, contentType = 'image/png', blob = mockBlob } = overrides
  return {
    ok,
    headers: { get: (key: string) => (key === 'content-type' ? contentType : null) },
    blob: () => Promise.resolve(blob),
  }
}

beforeEach(() => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(makeImageResponse()))
  vi.stubGlobal('URL', {
    createObjectURL: vi.fn(() => mockBlobUrl),
    revokeObjectURL: vi.fn(),
  })
})

describe('ChatFileCard', () => {
  const imageAttachment: ChatAttachment = {
    type: 'image',
    path: 'uploads/test.png',
    name: 'test.png',
    size: 102400,
    mime_type: 'image/png',
  }

  const fileAttachment: ChatAttachment = {
    type: 'file',
    path: 'uploads/report.csv',
    name: 'report.csv',
    size: 512000,
    mime_type: 'text/csv',
  }

  it('fetches image with Authorization header and renders via blob URL', async () => {
    const wrapper = mount(ChatFileCard, {
      props: { attachment: imageAttachment, instanceId: 'inst-1', role: 'user' },
    })
    await flushPromises()
    // fetch 应携带 Authorization
    expect(fetch).toHaveBeenCalledWith(
      expect.stringContaining('uploads/test.png'),
      expect.objectContaining({ headers: expect.objectContaining({ Authorization: 'Bearer test-token' }) })
    )
    // 图片 src 应为 blob URL
    const img = wrapper.find('img')
    expect(img.exists()).toBe(true)
    expect(img.attributes('src')).toBe(mockBlobUrl)
  })

  it('shows loading placeholder while fetching image', async () => {
    // fetch 永不 resolve，模拟加载中状态
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})))
    const wrapper = mount(ChatFileCard, {
      props: { attachment: imageAttachment, instanceId: 'inst-1' },
    })
    // 等待 onMounted 执行（设置 imageLoading = true）
    await nextTick()
    expect(wrapper.text()).toContain('加载中')
    expect(wrapper.find('img').exists()).toBe(false)
  })

  it('shows error placeholder when fetch fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))
    const wrapper = mount(ChatFileCard, {
      props: { attachment: imageAttachment, instanceId: 'inst-1' },
    })
    await flushPromises()
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.text()).toContain('图片加载失败')
  })

  it('shows error when server returns non-image content-type (e.g. JSON error)', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(makeImageResponse({ contentType: 'application/json' })))
    const wrapper = mount(ChatFileCard, {
      props: { attachment: imageAttachment, instanceId: 'inst-1' },
    })
    await flushPromises()
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.text()).toContain('图片加载失败')
  })

  it('renders file attachment with card layout', () => {
    const wrapper = mount(ChatFileCard, {
      props: { attachment: fileAttachment, instanceId: 'inst-1', role: 'user' },
    })
    expect(wrapper.find('img').exists()).toBe(false)
    expect(wrapper.text()).toContain('report.csv')
    expect(wrapper.text()).toContain('500.0 KB')
  })

  it('shows correct file icon for CSV', () => {
    const wrapper = mount(ChatFileCard, {
      props: { attachment: fileAttachment, instanceId: 'inst-1' },
    })
    expect(wrapper.text()).toContain('📊')
  })

  it('shows correct file icon for PDF', () => {
    const pdfAttachment: ChatAttachment = { ...fileAttachment, name: 'doc.pdf', path: 'uploads/doc.pdf' }
    const wrapper = mount(ChatFileCard, {
      props: { attachment: pdfAttachment, instanceId: 'inst-1' },
    })
    expect(wrapper.text()).toContain('📄')
  })

  it('shows correct file icon for unknown type', () => {
    const unknownAttachment: ChatAttachment = { ...fileAttachment, name: 'data.bin', path: 'uploads/data.bin' }
    const wrapper = mount(ChatFileCard, {
      props: { attachment: unknownAttachment, instanceId: 'inst-1' },
    })
    expect(wrapper.text()).toContain('📎')
  })

  it('formats file size in bytes', () => {
    const tinyFile: ChatAttachment = { ...fileAttachment, size: 512 }
    const wrapper = mount(ChatFileCard, {
      props: { attachment: tinyFile, instanceId: 'inst-1' },
    })
    expect(wrapper.text()).toContain('512 B')
  })

  it('formats file size in MB', () => {
    const bigFile: ChatAttachment = { ...fileAttachment, size: 2 * 1024 * 1024 }
    const wrapper = mount(ChatFileCard, {
      props: { attachment: bigFile, instanceId: 'inst-1' },
    })
    expect(wrapper.text()).toContain('2.0 MB')
  })

  it('has download button for file type', () => {
    const wrapper = mount(ChatFileCard, {
      props: { attachment: fileAttachment, instanceId: 'inst-1' },
    })
    expect(wrapper.text()).toContain('下载')
  })

  it('shows image filename below image', async () => {
    const wrapper = mount(ChatFileCard, {
      props: { attachment: imageAttachment, instanceId: 'inst-1' },
    })
    await flushPromises()
    expect(wrapper.text()).toContain('test.png')
  })
})
