function normalizeRelativePath(path) {
  return String(path || '')
    .trim()
    .replace(/\\/g, '/')
    .replace(/\/+/g, '/')
    .replace(/^\/+|\/+$/g, '')
}

function getBaseName(path) {
  const normalizedPath = normalizeRelativePath(path)
  if (!normalizedPath.includes('/')) return normalizedPath
  return normalizedPath.slice(normalizedPath.lastIndexOf('/') + 1)
}

/**
 * @param {Array<{ relativePath?: string, name?: string }>} entries
 * @param {string} sourcePath
 * @param {string} nextPath
 * @returns {string | null}
 */
export function detectMovedDestinationConflict(entries, sourcePath, nextPath) {
  const normalizedSourcePath = normalizeRelativePath(sourcePath)
  const normalizedNextPath = normalizeRelativePath(nextPath)
  const nextBaseName = getBaseName(normalizedNextPath)
  if (!nextBaseName) return null

  const conflictEntry = (entries || []).find((entry) => {
    const entryPath = normalizeRelativePath(entry?.relativePath || entry?.name || '')
    if (!entryPath) return false
    if (entryPath === normalizedSourcePath) return false
    return getBaseName(entryPath) === nextBaseName
  })

  return conflictEntry
    ? normalizeRelativePath(conflictEntry.relativePath || conflictEntry.name || '')
    : null
}

/**
 * @param {string | null | undefined} path
 * @param {string} sourcePath
 * @param {string} nextPath
 * @param {boolean} sourceIsDir
 * @returns {string | null}
 */
export function rewriteMovedRelativePath(path, sourcePath, nextPath, sourceIsDir) {
  const normalizedPath = normalizeRelativePath(path)
  const normalizedSourcePath = normalizeRelativePath(sourcePath)
  const normalizedNextPath = normalizeRelativePath(nextPath)

  if (!normalizedPath) return null
  if (!normalizedSourcePath || !normalizedNextPath) return normalizedPath
  if (normalizedPath === normalizedSourcePath) return normalizedNextPath
  if (sourceIsDir && normalizedPath.startsWith(`${normalizedSourcePath}/`)) {
    return `${normalizedNextPath}${normalizedPath.slice(normalizedSourcePath.length)}`
  }
  return normalizedPath
}

/**
 * @param {import('../types').DesktopFileEntry | null | undefined} entry
 * @param {string} sourcePath
 * @param {string} nextPath
 * @param {boolean} sourceIsDir
 * @returns {import('../types').DesktopFileEntry | null}
 */
export function rewriteMovedFileEntry(entry, sourcePath, nextPath, sourceIsDir) {
  if (!entry) return null
  const rewrittenPath = rewriteMovedRelativePath(
    entry.relativePath,
    sourcePath,
    nextPath,
    sourceIsDir,
  )
  if (!rewrittenPath) return null
  if (rewrittenPath === normalizeRelativePath(entry.relativePath)) {
    return entry
  }
  return {
    ...entry,
    key: rewrittenPath,
    name: getBaseName(rewrittenPath),
    relativePath: rewrittenPath,
  }
}

/**
 * @param {import('../types').DesktopWorkspaceViewState | null | undefined} state
 * @param {string} sourcePath
 * @param {string} nextPath
 * @param {boolean} sourceIsDir
 * @returns {{
 *   selectedFile: string | null
 *   activeTab: string | null
 *   openTabs: string[]
 * }}
 */
export function rewriteMovedWorkspaceFileState(state, sourcePath, nextPath, sourceIsDir) {
  const nextOpenTabs = Array.from(
    new Set(
      (state?.openTabs || [])
        .map((path) => rewriteMovedRelativePath(path, sourcePath, nextPath, sourceIsDir))
        .filter(Boolean),
    ),
  )

  return {
    selectedFile: rewriteMovedRelativePath(
      state?.selectedFile || null,
      sourcePath,
      nextPath,
      sourceIsDir,
    ),
    activeTab: rewriteMovedRelativePath(
      state?.activeTab || null,
      sourcePath,
      nextPath,
      sourceIsDir,
    ),
    openTabs: nextOpenTabs,
  }
}
