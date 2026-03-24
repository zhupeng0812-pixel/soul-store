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

const DEFAULT_HIDDEN_TOP_LEVEL_DIR_NAMES = new Set(['.openclaw', 'memory', 'skills', 'scripts'])
const DEFAULT_HIDDEN_TOP_LEVEL_FILE_NAMES = new Set([
  'agents.md',
  'bootstrap.md',
  'heartbeat.md',
  'identity.md',
  'memory.md',
  'soul.md',
  'tools.md',
  'user.md',
])

/**
 * @param {string} [path='']
 * @param {string | null | undefined} [hiddenRootKey=null]
 * @returns {string}
 */
function stripHiddenWorkspaceRoot(path = '', hiddenRootKey = null) {
  const normalizedPath = String(path || '').trim().replace(/^\/+/, '')
  if (!normalizedPath || !hiddenRootKey) {
    return normalizedPath
  }

  const normalizedHiddenRoot = String(hiddenRootKey || '').trim().replace(/^\/+/, '').replace(/\/+$/, '')
  if (!normalizedHiddenRoot) {
    return normalizedPath
  }
  if (normalizedPath === normalizedHiddenRoot) {
    return ''
  }
  if (normalizedPath.startsWith(`${normalizedHiddenRoot}/`)) {
    return normalizedPath.slice(normalizedHiddenRoot.length + 1)
  }
  return normalizedPath
}

/**
 * @param {{ key?: string, relativePath?: string, name?: string, label?: string, isDir?: boolean } | null | undefined} entry
 * @param {string | null | undefined} [hiddenRootKey=null]
 * @returns {boolean}
 */
export function isDefaultHiddenWorkspaceEntry(entry, hiddenRootKey = null) {
  if (!entry) {
    return false
  }

  const relativePath = stripHiddenWorkspaceRoot(entry.relativePath || entry.key || '', hiddenRootKey)
  if (!relativePath) {
    return false
  }

  const segments = relativePath.split('/').filter(Boolean)
  if (segments.length !== 1) {
    return false
  }

  const name = String(entry.name || entry.label || segments[0] || '').trim().toLowerCase()
  if (!name) {
    return false
  }

  if (entry.isDir) {
    return DEFAULT_HIDDEN_TOP_LEVEL_DIR_NAMES.has(name)
  }

  return DEFAULT_HIDDEN_TOP_LEVEL_FILE_NAMES.has(name)
}

/**
 * @template T extends { key?: string, relativePath?: string, name?: string, label?: string, isDir?: boolean }
 * @param {T[]} [nodes=[]]
 * @param {{ showAll?: boolean, hiddenRootKey?: string | null }} [options={}]
 * @returns {T[]}
 */
export function filterDefaultWorkspaceEntries(nodes = [], options = {}) {
  const { showAll = false, hiddenRootKey = null } = options
  if (showAll) {
    return nodes
  }
  return (nodes || []).filter((node) => !isDefaultHiddenWorkspaceEntry(node, hiddenRootKey))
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

function normalizeRelativeDirectoryPath(path = '') {
  return String(path || '')
    .trim()
    .replace(/\\/g, '/')
    .replace(/\/+/g, '/')
    .replace(/^\/+|\/+$/g, '')
}

function getBaseName(path = '') {
  const normalizedPath = String(path || '').replace(/\\/g, '/').replace(/^\/+|\/+$/g, '')
  if (!normalizedPath.includes('/')) return normalizedPath
  return normalizedPath.slice(normalizedPath.lastIndexOf('/') + 1)
}

/**
 * @param {string} relativePath
 * @param {boolean} isDir
 * @param {string} [targetDirectory='']
 * @returns {{
 *   ok: boolean,
 *   changed: boolean,
 *   nextPath: string,
 *   targetDirectory: string,
 *   message?: string,
 * }}
 */
export function resolveTreeMoveDestination(relativePath, isDir, targetDirectory = '') {
  const normalizedRelativePath = normalizeRelativeDirectoryPath(relativePath)
  const normalizedTargetDirectory = normalizeRelativeDirectoryPath(targetDirectory)

  if (!normalizedRelativePath) {
    return {
      ok: false,
      changed: false,
      nextPath: '',
      targetDirectory: normalizedTargetDirectory,
      message: '未找到要移动的文件或目录',
    }
  }

  const hasUnsafePathSegments = normalizedTargetDirectory
    .split('/')
    .filter(Boolean)
    .some((segment) => segment === '.' || segment === '..')
  if (hasUnsafePathSegments) {
    return {
      ok: false,
      changed: false,
      nextPath: normalizedRelativePath,
      targetDirectory: normalizedTargetDirectory,
      message: '目标目录不能包含 . 或 ..',
    }
  }

  if (
    isDir
    && (normalizedTargetDirectory === normalizedRelativePath
      || normalizedTargetDirectory.startsWith(`${normalizedRelativePath}/`))
  ) {
    return {
      ok: false,
      changed: false,
      nextPath: normalizedRelativePath,
      targetDirectory: normalizedTargetDirectory,
      message: '不能移动到当前目录自身或其子目录中',
    }
  }

  const nextPath = normalizedTargetDirectory
    ? `${normalizedTargetDirectory}/${getBaseName(normalizedRelativePath)}`
    : getBaseName(normalizedRelativePath)

  return {
    ok: true,
    changed: Boolean(nextPath && nextPath !== normalizedRelativePath),
    nextPath: nextPath || normalizedRelativePath,
    targetDirectory: normalizedTargetDirectory,
  }
}
