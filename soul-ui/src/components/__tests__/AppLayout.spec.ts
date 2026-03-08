import { defineComponent, nextTick } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import { createRouter, createMemoryHistory, RouterView, useRoute } from 'vue-router'
import { NMessageProvider } from 'naive-ui'
import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import AppLayout from '../layout/AppLayout.vue'

vi.mock('../../api/client', () => ({
  onApiError: vi.fn(),
}))

const ReusedView = defineComponent({
  name: 'ReusedView',
  setup() {
    const route = useRoute()
    const initialId = String(route.params.id ?? '')
    return { initialId }
  },
  template: '<div data-testid="route-content">{{ initialId }}</div>',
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

describe('AppLayout', () => {
  beforeEach(() => {
    vi.useFakeTimers()
  })

  afterEach(() => {
    vi.runOnlyPendingTimers()
    vi.useRealTimers()
  })

  it('remounts routed content when fullPath changes', async () => {
    const router = createRouter({
      history: createMemoryHistory(),
      routes: [
        {
          path: '/',
          component: AppLayout,
          children: [
            {
              path: 'chat/:id',
              component: ReusedView,
            },
          ],
        },
      ],
    })

    await router.push('/chat/alpha')
    await router.isReady()

    const wrapper = mount(TestShell, {
      global: {
        plugins: [router],
        stubs: {
          AppSidebar: { template: '<aside />' },
          AppHeader: { template: '<header />' },
          DashboardSkeleton: { template: '<div data-testid="skeleton" />' },
          transition: false,
        },
      },
    })

    vi.advanceTimersByTime(300)
    await flushPromises()
    await nextTick()

    const layout = wrapper.getComponent(AppLayout)
    expect(layout.classes()).toContain('h-full')
    expect(layout.classes()).toContain('w-full')
    expect(layout.classes()).toContain('overflow-hidden')
    expect(layout.get('main').classes()).toContain('min-h-0')
    expect(layout.get('main').classes()).toContain('overflow-auto')

    expect(wrapper.get('[data-testid=\"route-content\"]').text()).toBe('alpha')

    await router.push('/chat/beta')
    await flushPromises()
    await nextTick()

    expect(wrapper.get('[data-testid=\"route-content\"]').text()).toBe('beta')
  })
})
