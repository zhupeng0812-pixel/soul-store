import { describe, expect, it } from 'vitest'

import router, {
  isDingtalkBridgeCallbackQuery,
  isDingtalkBridgeCallbackRoute,
  normalizeDingtalkBridgeCallbackPath,
} from '../index'

describe('router dingtalk callback route', () => {
  it('resolves /login/callback to the login callback route', () => {
    const resolved = router.resolve('/login/callback')

    expect(resolved.name).toBe('LoginCallback')
    expect(resolved.meta.public).toBe(true)
    expect(resolved.meta.redirectIfAuth).toBeUndefined()
  })

  it('resolves runtime health monitoring route for admins', () => {
    const resolved = router.resolve('/monitoring/runtime-health')

    expect(resolved.name).toBe('RuntimeHealth')
    expect(resolved.meta.adminOnly).toBe(true)
    expect(resolved.meta.title).toBe('数据库运行态')
  })

  it('treats desktop dingtalk bridge callbacks as redirect-safe', () => {
    expect(
      isDingtalkBridgeCallbackQuery({
        code: 'desktop-code',
        state: 'soulstore-desktop:token',
      }),
    ).toBe(true)
  })

  it('treats mobile dingtalk bridge callbacks as redirect-safe', () => {
    expect(
      isDingtalkBridgeCallbackQuery({
        authCode: 'mobile-code',
        state: 'soulstore-mobile:token',
      }),
    ).toBe(true)
  })

  it('does not bypass normal login redirects without bridge state', () => {
    expect(
      isDingtalkBridgeCallbackQuery({
        code: 'web-code',
        state: 'soulstore:web-flow',
      }),
    ).toBe(false)
  })

  it('only treats login and login callback routes as bridge callback pages', () => {
    expect(
      isDingtalkBridgeCallbackRoute('/login/callback', {
        code: 'desktop-code',
        state: 'soulstore-desktop:token',
      }),
    ).toBe(true)

    expect(
      isDingtalkBridgeCallbackRoute('/login', {
        authCode: 'mobile-code',
        state: 'soulstore-mobile:token',
      }),
    ).toBe(true)

    expect(
      isDingtalkBridgeCallbackRoute('/chat', {
        code: 'desktop-code',
        state: 'soulstore-desktop:token',
      }),
    ).toBe(false)
  })

  it('normalizes legacy login bridge callbacks onto the callback route', () => {
    expect(
      normalizeDingtalkBridgeCallbackPath('/login', {
        code: 'desktop-code',
        state: 'soulstore-desktop:token',
      }),
    ).toBe('/login/callback')

    expect(
      normalizeDingtalkBridgeCallbackPath('/login', {
        code: 'web-code',
        state: 'soulstore:web-flow',
      }),
    ).toBe('/login')

    expect(
      normalizeDingtalkBridgeCallbackPath('/login/callback', {
        code: 'desktop-code',
        state: 'soulstore-desktop:token',
      }),
    ).toBe('/login/callback')
  })
})
