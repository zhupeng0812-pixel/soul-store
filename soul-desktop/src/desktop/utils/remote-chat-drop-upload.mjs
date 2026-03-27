export async function extractDroppedLocalPathsFromTransfer(dataTransfer) {
  const items = Array.from(dataTransfer?.items || [])
  const directoryKeys = new Set()
  const localPaths = []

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
    const localPath = String(
      (file && typeof file === 'object' ? Reflect.get(file, 'path') : '') || '',
    )
    if (localPath) {
      localPaths.push(localPath)
    }
  }

  if (localPaths.length) {
    return Array.from(new Set(localPaths))
  }

  const files = Array.from(dataTransfer?.files || [])
  return files
    .map((file) => ({
      path: String(
        (file && typeof file === 'object' ? Reflect.get(file, 'path') : '') || '',
      ),
      name: file.name,
    }))
    .filter((item) => item.path && !directoryKeys.has(item.name))
    .map((item) => item.path)
}
