import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { mount, flushPromises } from '@vue/test-utils'
import { h } from 'vue'
import EcsStatsCard from '../monitoring/EcsStatsCard.vue'

const getEcsStats = vi.fn()

vi.mock('../../api/monitoring', () => ({
  getEcsStats: (...args: unknown[]) => getEcsStats(...args),
}))

vi.mock('naive-ui', () => ({
  NAlert: {
    name: 'NAlert',
    setup(_: unknown, { slots }: { slots: Record<string, () => unknown> }) {
      return () => h('div', { class: 'n-alert' }, slots.default?.() as any)
    },
  },
  NButton: {
    name: 'NButton',
    setup(_: unknown, { slots }: { slots: Record<string, () => unknown> }) {
      return () => h('button', { class: 'n-button' }, slots.default?.() as any)
    },
  },
  NCard: {
    name: 'NCard',
    setup(_: unknown, { slots }: { slots: Record<string, () => unknown> }) {
      return () => h('section', { class: 'n-card' }, [
        slots['header-extra']?.() as any,
        slots.default?.() as any,
      ] as any)
    },
  },
  NProgress: {
    name: 'NProgress',
    props: ['percentage'],
    setup(props: { percentage: number }) {
      return () => h('div', { class: 'n-progress', 'data-percentage': props.percentage })
    },
  },
  NSpin: {
    name: 'NSpin',
    setup(_: unknown, { slots }: { slots: Record<string, () => unknown> }) {
      return () => h('div', { class: 'n-spin' }, slots.default?.() as any)
    },
  },
}))

describe('EcsStatsCard', () => {
  beforeEach(() => {
    vi.useFakeTimers()
    getEcsStats.mockReset()
  })

  afterEach(() => {
    vi.useRealTimers()
  })

  it('force refreshes on mount and interval when enabled', async () => {
    getEcsStats
      .mockResolvedValueOnce({
        ecs_id: 'ecs-1',
        cpu_usage_percent: 12,
        collected_at: '2026-03-10T00:00:00Z',
        from_cache: false,
      })
      .mockResolvedValueOnce({
        ecs_id: 'ecs-1',
        cpu_usage_percent: 18,
        collected_at: '2026-03-10T00:00:30Z',
        from_cache: false,
      })

    const wrapper = mount(EcsStatsCard, {
      props: {
        ecsId: 'ecs-1',
        autoRefreshMs: 30_000,
        forceRefreshOnMount: true,
        forceRefreshOnInterval: true,
      },
    })

    await flushPromises()

    expect(getEcsStats).toHaveBeenNthCalledWith(1, 'ecs-1', true)
    expect(wrapper.emitted('updated')?.[0]?.[0]).toMatchObject({
      ecs_id: 'ecs-1',
      cpu_usage_percent: 12,
    })

    vi.advanceTimersByTime(30_000)
    await flushPromises()

    expect(getEcsStats).toHaveBeenNthCalledWith(2, 'ecs-1', true)
    expect(wrapper.emitted('updated')?.[1]?.[0]).toMatchObject({
      ecs_id: 'ecs-1',
      cpu_usage_percent: 18,
    })
  })

  it('emits refresh-error when polling fails', async () => {
    getEcsStats.mockRejectedValueOnce(new Error('boom'))

    const wrapper = mount(EcsStatsCard, {
      props: {
        ecsId: 'ecs-1',
        forceRefreshOnMount: true,
      },
    })

    await flushPromises()

    expect(wrapper.emitted('refresh-error')?.[0]).toEqual(['资源监控加载失败'])
  })
})
