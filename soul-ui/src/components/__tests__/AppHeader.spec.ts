import { defineComponent } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import AppHeader from '../layout/AppHeader.vue'
import { clearPageBreadcrumbs, setPageBreadcrumbs } from '../layout/pageHeader'

vi.mock('../../stores/auth', () => ({
  useAuthStore: () => ({
    user: { type: 'admin' },
    displayName: '测试用户',
    logout: vi.fn(),
  }),
}))

vi.mock('../../api/client', () => ({
  resolveAvatarUrl: vi.fn(() => ''),
}))

const DummyView = defineComponent({
  template: '<div />',
})

function createTestRouter(path: string, name: string, title: string) {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      {
        path,
        name,
        component: DummyView,
        meta: { title },
      },
    ],
  })
}

describe('AppHeader', () => {
  afterEach(() => {
    clearPageBreadcrumbs()
  })

  it('renders fallback breadcrumbs from route metadata', async () => {
    const router = createTestRouter('/settings/users', 'UserList', '用户管理')
    await router.push('/settings/users')
    await router.isReady()

    const wrapper = mount(AppHeader, {
      global: {
        plugins: [router],
        stubs: {
          NAvatar: { template: '<div><slot /></div>' },
          NBreadcrumb: { template: '<nav><slot /></nav>' },
          NBreadcrumbItem: { template: '<span><slot /></span>' },
          NButton: { template: '<button><slot /></button>' },
          NDropdown: { template: '<div><slot /></div>' },
        },
      },
    })

    expect(wrapper.text()).toContain('设置')
    expect(wrapper.text()).toContain('用户管理')
    expect(wrapper.find('h1').exists()).toBe(false)
  })

  it('prefers page-provided breadcrumbs for dynamic detail titles', async () => {
    const router = createTestRouter('/souls/1', 'SoulDetail', '灵魂详情')
    await router.push('/souls/1')
    await router.isReady()
    setPageBreadcrumbs([
      { label: '总览', path: '/' },
      { label: '灵魂列表', path: '/souls' },
      { label: '客服助手' },
    ])

    const wrapper = mount(AppHeader, {
      global: {
        plugins: [router],
        stubs: {
          NAvatar: { template: '<div><slot /></div>' },
          NBreadcrumb: { template: '<nav><slot /></nav>' },
          NBreadcrumbItem: { template: '<span><slot /></span>' },
          NButton: { template: '<button><slot /></button>' },
          NDropdown: { template: '<div><slot /></div>' },
        },
      },
    })

    await flushPromises()

    expect(wrapper.text()).toContain('客服助手')
    expect(wrapper.text()).toContain('灵魂列表')
    expect(wrapper.find('h1').exists()).toBe(false)
  })
})
