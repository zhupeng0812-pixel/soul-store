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

export function buildSkillHomeSlug(namespace, name) {
  const normalizedNamespace = String(namespace || '').trim().replace(/^@+/, '')
  const normalizedName = String(name || '').trim()
  if (!normalizedNamespace || !normalizedName) return ''
  return `@${normalizedNamespace}/${normalizedName}`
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
