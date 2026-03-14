import { mount, flushPromises } from '@vue/test-utils'
import { createPinia, setActivePinia } from 'pinia'
import { createMemoryHistory, createRouter } from 'vue-router'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { defineComponent } from 'vue'
import IntroduceView from '../IntroduceView.vue'
import { useAuthStore } from '../../../stores/auth'

const DummyView = defineComponent({
  template: '<div />',
})

function createTestRouter() {
  return createRouter({
    history: createMemoryHistory(),
    routes: [
      { path: '/introduce', name: 'Introduce', component: IntroduceView },
      { path: '/login', name: 'Login', component: DummyView },
      { path: '/chat', name: 'ChatSelect', component: DummyView },
      { path: '/', name: 'Dashboard', component: DummyView },
    ],
  })
}

describe('IntroduceView', () => {
  const originalTitle = document.title
  const originalDescription = document.head.querySelector('meta[name="description"]')?.getAttribute('content') ?? null
  const originalColorScheme = document.documentElement.style.colorScheme
  const storageState = new Map<string, string>()
  let openSpy: ReturnType<typeof vi.spyOn>
  let pinia: ReturnType<typeof createPinia>

  const storageMock = {
    getItem: (key: string) => storageState.get(key) ?? null,
    setItem: (key: string, value: string) => {
      storageState.set(key, value)
    },
    removeItem: (key: string) => {
      storageState.delete(key)
    },
    clear: () => {
      storageState.clear()
    },
  }

  beforeEach(() => {
    storageState.clear()
    vi.stubGlobal('localStorage', storageMock)
    pinia = createPinia()
    setActivePinia(pinia)
    openSpy = vi.spyOn(window, 'open').mockImplementation(() => null)
  })

  afterEach(() => {
    storageState.clear()
    openSpy.mockRestore()
    vi.unstubAllGlobals()

    document.title = originalTitle
    document.documentElement.style.colorScheme = originalColorScheme

    let descriptionMeta = document.head.querySelector('meta[name="description"]')
    if (!originalDescription) {
      descriptionMeta?.remove()
      descriptionMeta = null
    } else if (descriptionMeta) {
      descriptionMeta.setAttribute('content', originalDescription)
    }
  })

  it('shows anonymous CTAs and updates page metadata', async () => {
    const router = createTestRouter()
    await router.push('/introduce')
    await router.isReady()

    const wrapper = mount(IntroduceView, {
      global: {
        plugins: [pinia, router],
      },
    })

    await flushPromises()

    expect(wrapper.text()).toContain('SoulStore，让灵魂、技能与工作区真正连起来')
    expect(wrapper.text()).toContain('立即登录')
    expect(wrapper.text()).toContain('注册 / 开通')
    expect(document.title).toContain('SoulStore')
    expect(document.head.querySelector('meta[name="description"]')?.getAttribute('content')).toContain('智能体工作平台')

    wrapper.unmount()
  })

  it('supports theme toggle and restores the previous color scheme on unmount', async () => {
    localStorage.setItem('soul_ui_introduce_theme', 'dark')

    const router = createTestRouter()
    await router.push('/introduce')
    await router.isReady()

    const wrapper = mount(IntroduceView, {
      global: {
        plugins: [pinia, router],
      },
    })

    await flushPromises()

    expect(wrapper.get('.introduce-page').attributes('data-theme')).toBe('dark')
    expect(document.documentElement.style.colorScheme).toBe('dark')

    const toggleButton = wrapper
      .findAll('button')
      .find((item) => item.text().includes('亮色模式'))

    if (!toggleButton) throw new Error('Expected theme toggle button')

    await toggleButton.trigger('click')
    await flushPromises()

    expect(wrapper.get('.introduce-page').attributes('data-theme')).toBe('light')
    expect(storageState.get('soul_ui_introduce_theme')).toBe('light')
    expect(document.documentElement.style.colorScheme).toBe('light')

    wrapper.unmount()

    expect(document.documentElement.style.colorScheme).toBe(originalColorScheme)
  })

  it('switches primary CTA to workspace entry for logged-in users', async () => {
    localStorage.setItem('soul_ui_refresh_token', 'refresh-token')

    const auth = useAuthStore()
    auth.user = {
      id: 'u-1',
      username: 'demo',
      display_name: 'Demo User',
      email: null,
      type: 'normal',
      org_id: 'org-1',
      department_ids: [],
      role_ids: [],
    }

    const router = createTestRouter()
    await router.push('/introduce')
    await router.isReady()

    const wrapper = mount(IntroduceView, {
      global: {
        plugins: [pinia, router],
      },
    })

    await flushPromises()

    const primaryButtons = wrapper.findAll('button').filter((item) => item.text().includes('进入工作台'))
    expect(primaryButtons.length).toBeGreaterThan(0)
    const firstPrimaryButton = primaryButtons[0]
    if (!firstPrimaryButton) throw new Error('Expected at least one primary CTA button')

    await firstPrimaryButton.trigger('click')
    await flushPromises()

    expect(router.currentRoute.value.path).toBe('/chat')

    wrapper.unmount()
  })
})
