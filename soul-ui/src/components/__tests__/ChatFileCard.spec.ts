import { describe, it, expect, vi } from 'vitest'
import { mount } from '@vue/test-utils'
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

  it('renders image attachment with img tag', () => {
    const wrapper = mount(ChatFileCard, {
      props: { attachment: imageAttachment, instanceId: 'inst-1', role: 'user' },
    })
    expect(wrapper.find('img').exists()).toBe(true)
    expect(wrapper.find('img').attributes('src')).toContain('uploads/test.png')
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

  it('shows image filename below image', () => {
    const wrapper = mount(ChatFileCard, {
      props: { attachment: imageAttachment, instanceId: 'inst-1' },
    })
    expect(wrapper.text()).toContain('test.png')
  })
})
