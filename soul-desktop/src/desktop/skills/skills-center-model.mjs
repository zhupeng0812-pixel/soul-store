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
