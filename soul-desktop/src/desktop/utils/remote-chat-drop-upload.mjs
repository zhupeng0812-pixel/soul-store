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
  const items = Array.from(dataTransfer?.items || []).map((item) => {
    let entry = null
    let file = null
    let handlePromise = null

    if (typeof item?.webkitGetAsEntry === 'function') {
      try {
        entry = item.webkitGetAsEntry()
      } catch {
        entry = null
      }
    }

    if (typeof item?.getAsFile === 'function') {
      try {
        file = item.getAsFile()
      } catch {
        file = null
      }
    }

    if (typeof item?.getAsFileSystemHandle === 'function') {
      try {
        handlePromise = item.getAsFileSystemHandle()
      } catch {
        handlePromise = null
      }
    }

    return {
      kind: item?.kind,
      entry,
      file,
      handlePromise,
    }
  })
  const directoryKeys = new Set()
  const localPaths = []
  const droppedFiles = []
  const fallbackFiles = dedupeDroppedFiles(Array.from(dataTransfer?.files || []).filter((file) => file))

  for (const item of items) {
    if (item.kind && item.kind !== 'file') continue

    let isDirectory = false

    if (item.handlePromise) {
      try {
        const handle = await item.handlePromise
        isDirectory = handle?.kind === 'directory'
      } catch {
        isDirectory = false
      }
    }

    if (!isDirectory) {
      if (item.entry?.isDirectory) {
        isDirectory = true
      }
    }

    if (isDirectory) {
      if (item.entry?.name) {
        directoryKeys.add(item.entry.name)
      }
      continue
    }

    const file = item.file
    if (file) {
      droppedFiles.push(file)
    }
    const localPath = await resolveDroppedFilePath(file)
    if (localPath) {
      localPaths.push(localPath)
    }
  }

  return {
    directoryKeys,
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
  const { directoryKeys, droppedFiles, fallbackFiles } = await collectDroppedTransferEntries(dataTransfer)
  if (droppedFiles.length) {
    return droppedFiles
  }
  const resolvedFallbackFiles = await Promise.all(fallbackFiles.map(async (file) => ({
    file,
    path: await resolveDroppedFilePath(file),
    isMarkedDirectory: directoryKeys.has(String(file?.name || '')),
  })))
  return resolvedFallbackFiles
    .filter((item) => !item.isMarkedDirectory || Boolean(item.path))
    .map((item) => item.file)
}
