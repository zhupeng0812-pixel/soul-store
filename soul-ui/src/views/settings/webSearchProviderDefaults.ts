import type { OrgOpenClawWebSearchConfigUpsert } from '../../types'

export const DEFAULT_WEB_SEARCH_PROVIDER = 'metaso'

const SUPPORTED_WEB_SEARCH_PROVIDERS = new Set(['metaso', 'kimi'])
const LEGACY_WEB_SEARCH_PROVIDER_ALIASES = new Map([['moonshot', 'kimi']])

export function normalizeWebSearchProvider(provider?: string | null): string {
  const normalized = (provider ?? '').trim().toLowerCase()
  const aliased = LEGACY_WEB_SEARCH_PROVIDER_ALIASES.get(normalized) ?? normalized
  return SUPPORTED_WEB_SEARCH_PROVIDERS.has(aliased) ? aliased : DEFAULT_WEB_SEARCH_PROVIDER
}

export function createDefaultWebSearchForm(): OrgOpenClawWebSearchConfigUpsert {
  return {
    enabled: false,
    provider: DEFAULT_WEB_SEARCH_PROVIDER,
    api_key: null,
  }
}
