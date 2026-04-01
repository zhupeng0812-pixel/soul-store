import { describe, expect, it } from 'vitest'
import {
  DEFAULT_WEB_SEARCH_PROVIDER,
  createDefaultWebSearchForm,
  normalizeWebSearchProvider,
} from '../webSearchProviderDefaults'

describe('webSearchProviderDefaults', () => {
  it('uses metaso as the default org-level provider', () => {
    expect(DEFAULT_WEB_SEARCH_PROVIDER).toBe('metaso')
    expect(createDefaultWebSearchForm()).toEqual({
      enabled: false,
      provider: 'metaso',
      api_key: null,
    })
  })

  it('keeps legacy moonshot values compatible with kimi', () => {
    expect(normalizeWebSearchProvider('moonshot')).toBe('kimi')
    expect(normalizeWebSearchProvider(' kimi ')).toBe('kimi')
  })

  it('falls back to metaso for empty or unknown values', () => {
    expect(normalizeWebSearchProvider()).toBe('metaso')
    expect(normalizeWebSearchProvider('')).toBe('metaso')
    expect(normalizeWebSearchProvider('unknown')).toBe('metaso')
  })
})
