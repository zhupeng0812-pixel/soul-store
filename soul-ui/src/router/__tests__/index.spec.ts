import { describe, expect, it } from 'vitest'

import router, { isDingtalkBridgeCallbackQuery } from '../index'

describe('router dingtalk callback route', () => {
  it('resolves /login/callback to the login callback route', () => {
    const resolved = router.resolve('/login/callback')

    expect(resolved.name).toBe('LoginCallback')
    expect(resolved.meta.public).toBe(true)
    expect(resolved.meta.redirectIfAuth).toBeUndefined()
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
})
