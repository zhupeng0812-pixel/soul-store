/**
 * @param {Array<{ key?: string, relativePath?: string, isDir?: boolean }>} entries
 * @param {string[]} [currentKeys=[]]
 */
export function deriveInitialExpandedKeys(entries = [], currentKeys = []) {
  const normalizedCurrentKeys = [...new Set((currentKeys || []).map(String).filter(Boolean))]

  if (normalizedCurrentKeys.length) {
    return normalizedCurrentKeys
  }

  if (!Array.isArray(entries) || entries.length !== 1) {
    return normalizedCurrentKeys
  }

  const [entry] = entries
  if (!entry?.isDir) {
    return normalizedCurrentKeys
  }

  const key = String(entry.key || entry.relativePath || '').trim()
  return key ? [key] : normalizedCurrentKeys
}

/**
 * @param {Array<{ key?: string, relativePath?: string, name?: string, label?: string, isDir?: boolean }>} entries
 * @returns {string | null}
 */
export function getHiddenWorkspaceRootKey(entries = []) {
  if (!Array.isArray(entries) || entries.length !== 1) {
    return null
  }

  const [entry] = entries
  if (!entry?.isDir) {
    return null
  }

  const key = String(entry.relativePath || entry.key || '').trim()
  const label = String(entry.name || entry.label || '').trim().toLowerCase()
  if (key !== 'workspace' || label !== 'workspace') {
    return null
  }

  return key
}

/**
 * @param {string[]} [keys=[]]
 * @param {string | null | undefined} [hiddenRootKey=null]
 */
export function normalizeExpandedKeys(keys = [], hiddenRootKey = null) {
  const normalized = [...new Set((keys || []).map(String).filter(Boolean))]
  if (!hiddenRootKey) {
    return normalized
  }
  return normalized.filter((key) => key !== hiddenRootKey)
}


/**
 * @template T extends { key?: string, relativePath?: string, label?: string, name?: string, isDir?: boolean, children?: T[] }
 * @param {T} node
 * @returns {T}
 */
function cloneTreeNode(node) {
  const children = Array.isArray(node.children) ? node.children.map((child) => cloneTreeNode(child)) : undefined
  return {
    ...node,
    children: children?.length ? children : node.isDir ? [] : undefined,
  }
}

/**
 * @param {{ key?: string, relativePath?: string, isDir?: boolean, children?: Array<any> }} node
 * @param {Set<string>} expandedKeys
 */
function collectExpandedDirectoryKeys(node, expandedKeys) {
  if (!node?.isDir || !Array.isArray(node.children) || node.children.length === 0) {
    return
  }

  const key = String(node.key || node.relativePath || '').trim()
  if (key) {
    expandedKeys.add(key)
  }

  for (const child of node.children) {
    collectExpandedDirectoryKeys(child, expandedKeys)
  }
}

/**
 * @template T extends { key?: string, relativePath?: string, label?: string, name?: string, isDir?: boolean, children?: T[] }
 * @param {T[]} [nodes=[]]
 * @param {string} [query='']
 * @returns {{ nodes: T[], expandedKeys: string[] }}
 */
export function filterTreeNodes(nodes = [], query = '') {
  const normalizedQuery = String(query || '').trim().toLowerCase()
  if (!normalizedQuery) {
    return {
      nodes,
      expandedKeys: [],
    }
  }

  const expandedKeys = new Set()

  /**
   * @param {T} node
   * @param {string[]} ancestors
   * @returns {T | null}
   */
  function visit(node, ancestors) {
    const key = String(node.key || node.relativePath || '').trim()
    const searchText = `${String(node.label || node.name || '').toLowerCase()} ${String(node.relativePath || node.key || '').toLowerCase()}`
    const selfMatch = searchText.includes(normalizedQuery)

    if (selfMatch && node.isDir) {
      for (const ancestor of ancestors) {
        expandedKeys.add(ancestor)
      }
      const cloned = cloneTreeNode(node)
      collectExpandedDirectoryKeys(cloned, expandedKeys)
      return cloned
    }

    const nextAncestors = key ? [...ancestors, key] : ancestors
    const filteredChildren = Array.isArray(node.children)
      ? node.children.map((child) => visit(child, nextAncestors)).filter(Boolean)
      : []

    if (!selfMatch && filteredChildren.length === 0) {
      return null
    }

    for (const ancestor of ancestors) {
      expandedKeys.add(ancestor)
    }
    if (filteredChildren.length && key) {
      expandedKeys.add(key)
    }

    return {
      ...node,
      children: filteredChildren.length ? filteredChildren : node.isDir ? [] : undefined,
    }
  }

  return {
    nodes: nodes.map((node) => visit(node, [])).filter(Boolean),
    expandedKeys: [...expandedKeys],
  }
}
