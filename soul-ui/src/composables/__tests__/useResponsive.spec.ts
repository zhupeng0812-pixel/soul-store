import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { nextTick } from 'vue'
import { mount } from '@vue/test-utils'
import { useResponsive } from '../useResponsive'

// 创建测试组件
const TestComponent = {
  setup() {
    return useResponsive()
  },
  template: '<div></div>'
}

describe('useResponsive', () => {
  let originalInnerWidth: number
  let originalInnerHeight: number

  beforeEach(() => {
    originalInnerWidth = window.innerWidth
    originalInnerHeight = window.innerHeight
  })

  afterEach(() => {
    Object.defineProperty(window, 'innerWidth', { value: originalInnerWidth, writable: true })
    Object.defineProperty(window, 'innerHeight', { value: originalInnerHeight, writable: true })
    vi.restoreAllMocks()
  })

  it('should initialize with current window size', () => {
    const wrapper = mount(TestComponent)
    expect(wrapper.vm.width).toBe(window.innerWidth)
    expect(wrapper.vm.height).toBe(window.innerHeight)
  })

  it('should detect mobile breakpoint (< 768px)', async () => {
    Object.defineProperty(window, 'innerWidth', { value: 375, writable: true })
    const wrapper = mount(TestComponent)
    
    window.dispatchEvent(new Event('resize'))
    await nextTick()
    
    expect(wrapper.vm.isMobile).toBe(true)
    expect(wrapper.vm.isTablet).toBe(false)
    expect(wrapper.vm.isDesktop).toBe(false)
    expect(wrapper.vm.isWide).toBe(false)
  })

  it('should detect tablet breakpoint (768px - 1023px)', async () => {
    Object.defineProperty(window, 'innerWidth', { value: 900, writable: true })
    const wrapper = mount(TestComponent)
    
    window.dispatchEvent(new Event('resize'))
    await nextTick()
    
    expect(wrapper.vm.isMobile).toBe(false)
    expect(wrapper.vm.isTablet).toBe(true)
    expect(wrapper.vm.isDesktop).toBe(false)
    expect(wrapper.vm.isWide).toBe(false)
  })

  it('should detect desktop breakpoint (1024px - 1279px)', async () => {
    Object.defineProperty(window, 'innerWidth', { value: 1200, writable: true })
    const wrapper = mount(TestComponent)
    
    window.dispatchEvent(new Event('resize'))
    await nextTick()
    
    expect(wrapper.vm.isMobile).toBe(false)
    expect(wrapper.vm.isTablet).toBe(false)
    expect(wrapper.vm.isDesktop).toBe(true)
    expect(wrapper.vm.isWide).toBe(false)
  })

  it('should detect wide breakpoint (>= 1280px)', async () => {
    Object.defineProperty(window, 'innerWidth', { value: 1920, writable: true })
    const wrapper = mount(TestComponent)
    
    window.dispatchEvent(new Event('resize'))
    await nextTick()
    
    expect(wrapper.vm.isMobile).toBe(false)
    expect(wrapper.vm.isTablet).toBe(false)
    expect(wrapper.vm.isDesktop).toBe(false)
    expect(wrapper.vm.isWide).toBe(true)
  })

  it('should detect narrow screen (< 1280px)', async () => {
    Object.defineProperty(window, 'innerWidth', { value: 1024, writable: true })
    const wrapper = mount(TestComponent)
    
    window.dispatchEvent(new Event('resize'))
    await nextTick()
    
    expect(wrapper.vm.isNarrowScreen).toBe(true)
  })

  it('should return correct grid columns for different widths', async () => {
    const testCases = [
      { width: 375, expected: 1 },
      { width: 768, expected: 2 },
      { width: 1024, expected: 3 },
      { width: 1280, expected: 4 },
      { width: 1920, expected: 4 },
    ]

    for (const { width, expected } of testCases) {
      Object.defineProperty(window, 'innerWidth', { value: width, writable: true })
      const wrapper = mount(TestComponent)
      
      window.dispatchEvent(new Event('resize'))
      await nextTick()
      
      expect(wrapper.vm.gridCols).toBe(expected)
    }
  })
})
