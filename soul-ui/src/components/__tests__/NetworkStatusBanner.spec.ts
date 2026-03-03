import { describe, it, expect, vi, beforeEach } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { h, ref } from 'vue'
import NetworkStatusBanner from '../layout/NetworkStatusBanner.vue'

// Mock Naive UI 组件
vi.mock('naive-ui', () => ({
  NAlert: {
    name: 'NAlert',
    props: ['type', 'showIcon'],
    setup(props: any, { slots }: any) {
      return () => h('div', { class: `n-alert n-alert--${props.type}` }, slots)
    }
  },
  NConfigProvider: {
    name: 'NConfigProvider',
    setup(_: any, { slots }: any) {
      return () => h('div', { class: 'n-config-provider' }, slots)
    }
  }
}))

// Mock useNetworkStatus
const mockIsOnline = ref(true)
const mockWasOffline = ref(false)

vi.mock('../../composables/useNetworkStatus', () => ({
  useNetworkStatus: () => ({
    isOnline: mockIsOnline,
    wasOffline: mockWasOffline,
  }),
}))

describe('NetworkStatusBanner', () => {
  beforeEach(() => {
    mockIsOnline.value = true
    mockWasOffline.value = false
  })

  const mountComponent = () => {
    return mount(NetworkStatusBanner)
  }

  it('does not show banner when online', () => {
    mockIsOnline.value = true
    mockWasOffline.value = false
    
    const wrapper = mountComponent()
    const alerts = wrapper.findAll('.n-alert')
    
    // 在线时不显示任何警告
    expect(alerts.length).toBe(0)
  })

  it('shows offline banner when network is disconnected', async () => {
    mockIsOnline.value = false
    mockWasOffline.value = false
    
    const wrapper = mountComponent()
    await flushPromises()
    
    // 应该显示离线警告
    const alert = wrapper.find('.n-alert--warning')
    expect(alert.exists()).toBe(true)
  })

  it('shows recovered banner when back online after offline', async () => {
    mockIsOnline.value = true
    mockWasOffline.value = true
    
    const wrapper = mountComponent()
    await flushPromises()
    
    // 应该显示恢复成功警告
    const alert = wrapper.find('.n-alert--success')
    expect(alert.exists()).toBe(true)
  })
})
