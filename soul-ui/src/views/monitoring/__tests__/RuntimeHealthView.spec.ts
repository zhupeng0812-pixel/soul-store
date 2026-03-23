import { mount, flushPromises } from '@vue/test-utils'
import { describe, expect, it, vi, beforeEach } from 'vitest'

import RuntimeHealthView from '../RuntimeHealthView.vue'

const { getDatabaseRuntimeHealth } = vi.hoisted(() => ({
  getDatabaseRuntimeHealth: vi.fn(),
}))

vi.mock('../../../api/monitoring', () => ({
  getDatabaseRuntimeHealth,
}))

describe('RuntimeHealthView', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders runtime health snapshot returned by the monitoring API', async () => {
    getDatabaseRuntimeHealth.mockResolvedValueOnce({
      status: 'warning',
      checked_at: '2026-03-23T10:00:00Z',
      issues: ['idle in transaction count=2 oldest=91.5s'],
      pool: {
        implementation: 'AsyncAdaptedQueuePool',
        size: 5,
        checked_in: 2,
        checked_out: 3,
        overflow: 0,
        raw_status: 'Pool size: 5',
      },
      transactions: {
        idle_in_transaction: 2,
        oldest_idle_in_transaction_seconds: 91.5,
        idle_in_transaction_session_timeout: '60s',
      },
    })

    const wrapper = mount(RuntimeHealthView, {
      global: {
        stubs: {
          NAlert: { template: '<div><slot /></div>' },
          NButton: { template: '<button><slot /></button>' },
          NCard: { template: '<section><slot name="header" /><slot /></section>' },
          NDescriptions: { template: '<dl><slot /></dl>' },
          NDescriptionsItem: { template: '<div><slot name="label" /><slot /></div>' },
          NSpin: { template: '<div><slot /></div>' },
          NTag: { template: '<span><slot /></span>' },
        },
      },
    })

    await flushPromises()

    expect(getDatabaseRuntimeHealth).toHaveBeenCalledTimes(1)
    expect(wrapper.text()).toContain('数据库运行态')
    expect(wrapper.text()).toContain('warning')
    expect(wrapper.text()).toContain('idle in transaction')
    expect(wrapper.text()).toContain('60s')
    expect(wrapper.text()).toContain('AsyncAdaptedQueuePool')
  })
})
