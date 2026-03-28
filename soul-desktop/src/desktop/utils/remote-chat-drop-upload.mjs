function getDroppedItemKey(file) {
  if (!file || typeof file !== 'object') {
    return ''
  }
  const name = String(file.name || '')
  const size = Number(file.size || 0)
  const lastModified = Number(file.lastModified || 0)
  return `${name}::${size}::${lastModified}`
}

function dedupeDroppedFiles(files) {
  const seen = new Set()
  return files.filter((file) => {
    const key = getDroppedItemKey(file)
    if (!key || seen.has(key)) {
      return false
    }
    seen.add(key)
    return true
  })
}

async function collectDroppedTransferEntries(dataTransfer) {
  const items = Array.from(dataTransfer?.items || [])
  const directoryKeys = new Set()
  const localPaths = []
  const droppedFiles = []

  for (const item of items) {
    if (item.kind && item.kind !== 'file') continue

    let entry = null
    let isDirectory = false

    if (typeof item.getAsFileSystemHandle === 'function') {
      try {
        const handle = await item.getAsFileSystemHandle()
        isDirectory = handle?.kind === 'directory'
      } catch {
        isDirectory = false
      }
    }

    if (!isDirectory) {
      entry = typeof item.webkitGetAsEntry === 'function' ? item.webkitGetAsEntry() : null
      if (entry?.isDirectory) {
        isDirectory = true
      }
    }

    if (isDirectory) {
      if (entry?.name) {
        directoryKeys.add(entry.name)
      }
      continue
    }

    const file = typeof item.getAsFile === 'function' ? item.getAsFile() : null
    if (file) {
      droppedFiles.push(file)
    }
    const localPath = await resolveDroppedFilePath(file)
    if (localPath) {
      localPaths.push(localPath)
    }
  }

  const fallbackFiles = Array.from(dataTransfer?.files || []).filter(
    (file) => file && !directoryKeys.has(file.name),
  )

  return {
    localPaths,
    droppedFiles: dedupeDroppedFiles(droppedFiles),
    fallbackFiles: dedupeDroppedFiles(fallbackFiles),
  }
}

async function resolveDroppedFilePath(file) {
  if (!file || typeof file !== 'object') {
    return ''
  }

  const bridgePathResolver = globalThis.window?.desktop?.app?.getPathForFile
  if (typeof bridgePathResolver === 'function') {
    try {
      const localPath = await bridgePathResolver(file)
      if (typeof localPath === 'string' && localPath) {
        return localPath
      }
    } catch {
      // Ignore bridge failures and fall back to the legacy File.path field.
    }
  }

  return String(Reflect.get(file, 'path') || '')
}

export async function extractDroppedLocalPathsFromTransfer(dataTransfer) {
  const { localPaths, fallbackFiles } = await collectDroppedTransferEntries(dataTransfer)

  if (localPaths.length) {
    return Array.from(new Set(localPaths))
  }

  const resolvedFiles = await Promise.all(fallbackFiles.map(async (file) => ({
    path: await resolveDroppedFilePath(file),
    name: file.name,
  })))
  return resolvedFiles
    .filter((item) => item.path)
    .map((item) => item.path)
}

export async function extractDroppedFilesFromTransfer(dataTransfer) {
  const { droppedFiles, fallbackFiles } = await collectDroppedTransferEntries(dataTransfer)
  if (droppedFiles.length) {
    return droppedFiles
  }
  return fallbackFiles
}
