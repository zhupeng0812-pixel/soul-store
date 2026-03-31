export function aggregateRuntimeSkillsBySlug(entries = []) {
  const bySlug = new Map()
  for (const entry of entries) {
    const slug = String(entry?.slug || '').trim()
    if (!slug) continue
    const current = bySlug.get(slug) || {
      key: slug,
      slug,
      displayName: slug,
      description: '',
      paths: [],
      scopes: new Set(),
      updatedAt: null,
      sourceRoots: new Set(),
      platformInstall: null,
      canUninstall: false,
    }
    const path = String(entry?.path || '').trim()
    if (path) current.paths.push(path)
    const scope = String(entry?.scope || '').trim()
    if (scope) current.scopes.add(scope)
    const sourceRoot = String(entry?.sourceRoot || '').trim()
    if (sourceRoot) current.sourceRoots.add(sourceRoot)
    if (typeof entry?.displayName === 'string' && entry.displayName.trim()) {
      current.displayName = entry.displayName.trim()
    }
    if (typeof entry?.description === 'string' && entry.description.trim()) {
      current.description = entry.description.trim()
    }
    if (!current.platformInstall && entry?.platformInstall) {
      current.platformInstall = entry.platformInstall
    }
    if (!current.platformInstall && !entry?.platformInstall && scope === 'workspace') {
      current.canUninstall = true
    }
    if (current.platformInstall) {
      current.canUninstall = false
    }
    const updatedAt = typeof entry?.updatedAt === 'string' ? entry.updatedAt : null
    if (updatedAt && (!current.updatedAt || updatedAt > current.updatedAt)) {
      current.updatedAt = updatedAt
    }
    bySlug.set(slug, current)
  }

  return [...bySlug.values()]
    .map((entry) => ({
      ...entry,
      paths: [...entry.paths].sort(),
      scopes: [...entry.scopes].sort(),
      sourceRoots: [...entry.sourceRoots].sort(),
      pathCount: entry.paths.length,
    }))
    .sort((left, right) => left.slug.localeCompare(right.slug, 'zh-CN'))
}

export function mergeStoreSkillsWithInstalledState(skills = [], installedSlugs = new Set()) {
  return [...skills]
    .map((skill) => ({
      ...skill,
      installed: installedSlugs.has(skill.slug),
      key: skill.id || skill.slug,
    }))
    .sort((left, right) => {
      if (left.installed !== right.installed) {
        return left.installed ? -1 : 1
      }
      return String(left.displayName || left.name || left.slug).localeCompare(
        String(right.displayName || right.name || right.slug),
        'zh-CN',
      )
    })
}

/**
 * @typedef {{
 *   requiresEnv?: string[] | null
 * }} CredentialCarrier
 */

/**
 * @typedef {{
 *   id?: string | null
 *   env?: string | null
 *   label?: string | null
 *   description?: string | null
 *   secret?: boolean | null
 *   required?: boolean | null
 *   input?: string | null
 *   helpUrl?: string | null
 *   group?: string | null
 * }} SkillCredentialDescriptorLike
 */

/**
 * @typedef {{
 *   credentials?: SkillCredentialDescriptorLike[] | null
 * }} SkillDetailWithCredentials
 */

/**
 * @param {CredentialCarrier | null | undefined} item
 * @param {SkillDetailWithCredentials | null | undefined} detail
 * @returns {Array<{
 *   id: string
 *   env: string
 *   label: string
 *   description: string
 *   secret: boolean
 *   required: boolean
 *   input: 'password' | 'text' | 'url'
 *   helpUrl: string | null
 *   group: string | null
 *   source: 'descriptor' | 'requires_env'
 * }>}
 */
export function resolveSkillCredentialFields(item = null, detail = null) {
  const descriptors = Array.isArray(detail?.credentials) ? detail.credentials : []
  if (descriptors.length) {
    return descriptors
      .map((entry) => {
        const env = String(entry?.env || '').trim()
        if (!env) return null
        return {
          id: String(entry?.id || env).trim() || env,
          env,
          label: String(entry?.label || env).trim() || env,
          description: String(entry?.description || '').trim(),
          secret: entry?.secret !== false,
          required: entry?.required !== false,
          input: entry?.input === 'text' || entry?.input === 'url' ? entry.input : 'password',
          helpUrl: String(entry?.helpUrl || '').trim() || null,
          group: String(entry?.group || '').trim() || null,
          source: 'descriptor',
        }
      })
      .filter(Boolean)
  }

  const envNames = Array.isArray(item?.requiresEnv) ? item.requiresEnv : []
  const seen = new Set()
  return envNames
    .map((rawEnv) => String(rawEnv || '').trim())
    .filter((env) => {
      if (!env || seen.has(env)) return false
      seen.add(env)
      return true
    })
    .map((env) => ({
      id: env,
      env,
      label: env,
      description: '',
      secret: true,
      required: true,
      input: 'password',
      helpUrl: null,
      group: null,
      source: 'requires_env',
    }))
}

/**
 * @param {CredentialCarrier | null | undefined} item
 * @param {SkillDetailWithCredentials | null | undefined} detail
 * @returns {string[]}
 */
export function collectSkillCredentialEnvKeys(item = null, detail = null) {
  return resolveSkillCredentialFields(item, detail).map((entry) => entry.env)
}
