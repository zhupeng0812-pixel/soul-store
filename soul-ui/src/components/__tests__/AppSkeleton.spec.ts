import { describe, it, expect } from 'vitest'
import { mount } from '@vue/test-utils'
import AppSkeleton from '../ui/AppSkeleton.vue'

describe('AppSkeleton', () => {
  it('renders with default props', () => {
    const wrapper = mount(AppSkeleton)
    expect(wrapper.find('.skeleton').exists()).toBe(true)
    expect(wrapper.find('.skeleton--text').exists()).toBe(true)
    expect(wrapper.find('.skeleton--animated').exists()).toBe(true)
  })

  it('renders different types', () => {
    const types = ['card', 'text', 'title', 'avatar', 'button', 'image'] as const
    
    types.forEach(type => {
      const wrapper = mount(AppSkeleton, {
        props: { type }
      })
      expect(wrapper.find(`.skeleton--${type}`).exists()).toBe(true)
    })
  })

  it('applies custom width and height', () => {
    const wrapper = mount(AppSkeleton, {
      props: {
        width: '200px',
        height: 100
      }
    })
    
    const skeleton = wrapper.find('.skeleton')
    expect(skeleton.attributes('style')).toContain('width: 200px')
    expect(skeleton.attributes('style')).toContain('height: 100px')
  })

  it('disables animation when animated is false', () => {
    const wrapper = mount(AppSkeleton, {
      props: { animated: false }
    })
    expect(wrapper.find('.skeleton--animated').exists()).toBe(false)
  })

  it('applies round style when round is true', () => {
    const wrapper = mount(AppSkeleton, {
      props: { round: true }
    })
    expect(wrapper.find('.skeleton--round').exists()).toBe(true)
  })

  it('applies custom class', () => {
    const wrapper = mount(AppSkeleton, {
      props: { class: 'custom-class' }
    })
    expect(wrapper.find('.custom-class').exists()).toBe(true)
  })
})
