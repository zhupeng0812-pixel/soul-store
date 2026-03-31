function normalizeServerOrigin(value) {
  const raw = String(value || '').trim()
  if (!raw) return ''
  try {
    const url = new URL(raw)
    url.hash = ''
    url.search = ''
    url.pathname = ''
    return url.origin
  } catch {
    return raw.replace(/\/+$/, '')
  }
}

const ALLOWED_CREDENTIAL_INPUTS = new Set(['password', 'text', 'url'])

export function buildSkillHomeSlug(namespace, name) {
  const normalizedNamespace = String(namespace || '').trim().replace(/^@+/, '')
  const normalizedName = String(name || '').trim()
  if (!normalizedNamespace || !normalizedName) return ''
  return `@${normalizedNamespace}/${normalizedName}`
}

export function normalizeSkillHomeCredentialDescriptor(input = {}, fallbackIndex = 0) {
  const env = String(input?.env || '').trim()
  if (!env) return null
  const secret = input?.secret !== false
  const normalizedInput = String(input?.input || '').trim().toLowerCase()
  return {
    id: String(input?.id || `credential_${fallbackIndex + 1}`).trim() || `credential_${fallbackIndex + 1}`,
    env,
    label: String(input?.label || env).trim() || env,
    description: String(input?.description || '').trim(),
    secret,
    required: input?.required !== false,
    input: ALLOWED_CREDENTIAL_INPUTS.has(normalizedInput)
      ? normalizedInput
      : (secret ? 'password' : 'text'),
    helpUrl: String(input?.help_url || input?.helpUrl || '').trim() || null,
    group: String(input?.group || '').trim() || null,
  }
}

export function normalizeSkillHomeCredentialDescriptors(inputs = []) {
  if (!Array.isArray(inputs)) return []
  const items = []
  const seenEnvs = new Set()
  for (const [index, input] of inputs.entries()) {
    const normalized = normalizeSkillHomeCredentialDescriptor(input, index)
    if (!normalized || seenEnvs.has(normalized.env)) continue
    seenEnvs.add(normalized.env)
    items.push(normalized)
  }
  return items
}

export function normalizeSkillHomeCatalogItem(input = {}) {
  const namespace = String(input.namespace || '').trim()
  const name = String(input.name || '').trim()
  return {
    id: String(input.id || buildSkillHomeSlug(namespace, name)),
    slug: buildSkillHomeSlug(namespace, name),
    namespace,
    name,
    displayName: String(input.display_name || name || buildSkillHomeSlug(namespace, name)),
    description: typeof input.description === 'string' ? input.description : null,
    author: typeof input.author === 'string' ? input.author : namespace || null,
    tags: Array.isArray(input.tags)
      ? input.tags.map((value) => String(value || '').trim()).filter(Boolean)
      : [],
    license: typeof input.license === 'string' ? input.license : null,
    homepage: typeof input.homepage === 'string' ? input.homepage : null,
    latestVersion: typeof input.latest_version === 'string' ? input.latest_version : null,
    downloadUrl: typeof input.download_url === 'string' ? input.download_url : null,
    createdAt: typeof input.created_at === 'string' ? input.created_at : null,
    updatedAt: typeof input.updated_at === 'string' ? input.updated_at : null,
  }
}

export function normalizeSkillHomeCatalogCacheEntry(input = {}) {
  return {
    serverOrigin: normalizeServerOrigin(input.serverOrigin),
    catalogVersion: Number.isFinite(Number(input.catalogVersion)) ? Number(input.catalogVersion) : 0,
    checkedAt: typeof input.checkedAt === 'string' ? input.checkedAt : null,
    skills: Array.isArray(input.skills) ? input.skills : [],
  }
}

export function shouldRefreshSkillHomeCatalog(cacheEntry, versionPayload) {
  const cachedVersion = Number(cacheEntry?.catalogVersion ?? 0)
  const remoteVersion = Number(versionPayload?.catalog_version ?? 0)
  if (!remoteVersion) return false
  return cachedVersion !== remoteVersion
}
