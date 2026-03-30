function normalizePath(value) {
  return String(value || '').trim().replace(/^\/+/, '')
}

export function resolvePersistedWorkspaceFilePath(workspaceState) {
  const candidates = [
    workspaceState?.selectedFile,
    workspaceState?.activeTab,
    ...(Array.isArray(workspaceState?.openTabs) ? workspaceState.openTabs : []),
  ]

  for (const candidate of candidates) {
    const normalizedCandidate = normalizePath(candidate)
    if (normalizedCandidate) {
      return normalizedCandidate
    }
  }

  return null
}

export function shouldHydrateRemoteWorkspaceBeforeInitialSelection(workspace, workspaceState) {
  return workspace?.workspaceType === 'remote_shell'
    && !resolvePersistedWorkspaceFilePath(workspaceState)
}

function getEntryPath(entry) {
  return normalizePath(entry?.relativePath || entry?.value || entry?.key || '')
}

function isDirectoryEntry(entry) {
  if (!entry) return false
  if (entry.kind === 'dir') return true
  return entry.isDir === true
}

function isFileEntry(entry) {
  if (!entry) return false
  if (entry.kind === 'file') return true
  return entry.isDir === false
}

async function findFirstAvailableFilePath(listDirectory, rootPath = '', visitedPaths = new Set()) {
  const normalizedRootPath = normalizePath(rootPath)
  if (visitedPaths.has(normalizedRootPath)) {
    return null
  }
  visitedPaths.add(normalizedRootPath)

  let entries = []
  try {
    entries = await listDirectory(normalizedRootPath)
  } catch {
    return null
  }
  if (!Array.isArray(entries) || entries.length === 0) {
    return null
  }

  for (const entry of entries) {
    if (!isFileEntry(entry)) continue
    const filePath = getEntryPath(entry)
    if (filePath) {
      return filePath
    }
  }

  for (const entry of entries) {
    if (!isDirectoryEntry(entry)) continue
    const directoryPath = getEntryPath(entry)
    if (!directoryPath) continue
    const nestedFilePath = await findFirstAvailableFilePath(listDirectory, directoryPath, visitedPaths)
    if (nestedFilePath) {
      return nestedFilePath
    }
  }

  return null
}

export async function resolveInitialWorkspaceFilePath({ workspaceState, listDirectory }) {
  const persistedFilePath = resolvePersistedWorkspaceFilePath(workspaceState)
  if (persistedFilePath) {
    return persistedFilePath
  }
  if (typeof listDirectory !== 'function') {
    return null
  }
  return findFirstAvailableFilePath(listDirectory)
}
