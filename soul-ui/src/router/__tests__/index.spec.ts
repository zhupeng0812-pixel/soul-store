import { describe, expect, it } from 'vitest'

import router from '../index'

describe('router dingtalk callback route', () => {
  it('resolves /login/callback to the login callback route', () => {
    const resolved = router.resolve('/login/callback')

    expect(resolved.name).toBe('LoginCallback')
    expect(resolved.meta.public).toBe(true)
    expect(resolved.meta.redirectIfAuth).toBeUndefined()
  })
})
