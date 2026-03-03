import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { useNetworkStatus } from '../useNetworkStatus'

// 创建一个测试组件来使用 composable
const TestComponent = {
  setup() {
    return useNetworkStatus()
  },
  template: '<div></div>'
}

describe('useNetworkStatus', () => {
  let originalOnLine: boolean

  beforeEach(() => {
    originalOnLine = navigator.onLine
    vi.useFakeTimers()
  })

  afterEach(() => {
    Object.defineProperty(navigator, 'onLine', {
      value: originalOnLine,
      writable: true,
      configurable: true,
    })
    vi.useRealTimers()
    vi.restoreAllMocks()
  })

  it('should initialize with current online status', () => {
    Object.defineProperty(navigator, 'onLine', { value: true, writable: true, configurable: true })
    const wrapper = mount(TestComponent)
    
    expect(wrapper.vm.isOnline).toBe(true)
  })

  it('should detect offline status', async () => {
    Object.defineProperty(navigator, 'onLine', { value: true, writable: true, configurable: true })
    const wrapper = mount(TestComponent)
    
    expect(wrapper.vm.isOnline).toBe(true)
    expect(wrapper.vm.wasOffline).toBe(false)
    
    // 模拟离线
    Object.defineProperty(navigator, 'onLine', { value: false, writable: true, configurable: true })
    window.dispatchEvent(new Event('offline'))
    await nextTick()
    
    expect(wrapper.vm.isOnline).toBe(false)
  })

  it('should detect online status after being offline', async () => {
    Object.defineProperty(navigator, 'onLine', { value: false, writable: true, configurable: true })
    const wrapper = mount(TestComponent)
    
    // 初始离线
    expect(wrapper.vm.isOnline).toBe(false)
    
    // 恢复在线
    Object.defineProperty(navigator, 'onLine', { value: true, writable: true, configurable: true })
    window.dispatchEvent(new Event('online'))
    await nextTick()
    
    expect(wrapper.vm.isOnline).toBe(true)
    expect(wrapper.vm.wasOffline).toBe(true)
  })

  it('should reset wasOffline after 3 seconds', async () => {
    Object.defineProperty(navigator, 'onLine', { value: false, writable: true, configurable: true })
    const wrapper = mount(TestComponent)
    
    // 恢复在线
    Object.defineProperty(navigator, 'onLine', { value: true, writable: true, configurable: true })
    window.dispatchEvent(new Event('online'))
    await nextTick()
    
    expect(wrapper.vm.wasOffline).toBe(true)
    
    // 等待 3 秒
    vi.advanceTimersByTime(3000)
    await nextTick()
    
    expect(wrapper.vm.wasOffline).toBe(false)
  })
})
