import { computed, ref, shallowRef } from 'vue'

import { buildFileBreadcrumbSegments } from '../utils/file-breadcrumbs.mjs'

export function createDesktopFileNavigationController(options) {
  const currentEntry = shallowRef(null)
  const currentPath = ref(null)
  const previewSource = shallowRef(null)
  const pendingSaveFailures = ref({})
  const breadcrumbPopover = ref({
    visible: false,
    rootPath: null,
    status: 'idle',
  })
  const popoverOptionsByRoot = ref({})
  const pendingSaveFailureRevisionByPath = ref({})
  let generation = 0
  let popoverRequestId = 0
  let latestPopoverRequestIdByRoot = {}

  /**
   * @param {import('../types').DesktopFileEntry | null | undefined} entry
   */
  function setCurrentEntry(entry) {
    currentEntry.value = entry
    currentPath.value = entry?.relativePath || null
  }

  /**
   * @param {import('../types').DesktopFileEntry | null | undefined} [entry=null]
   */
  function reset(entry = null) {
    generation += 1
    previewSource.value = null
    pendingSaveFailures.value = {}
    breadcrumbPopover.value = {
      visible: false,
      rootPath: null,
      status: 'idle',
    }
    popoverOptionsByRoot.value = {}
    pendingSaveFailureRevisionByPath.value = {}
    latestPopoverRequestIdByRoot = {}
    setCurrentEntry(entry)
  }

  function isCurrentGeneration(targetGeneration) {
    return generation === targetGeneration
  }

  /**
   * @returns {Array<{kind: 'dir' | 'file', label: string, relativePath: string}>}
   */
  function getBreadcrumbSegments() {
    return buildFileBreadcrumbSegments(currentPath.value || '')
  }

  function normalizeDirectoryPath(relativePath) {
    return String(relativePath || '')
      .replace(/^\/+/, '')
      .replace(/\/+$/, '')
  }

  function getPopoverOptions(rootPath) {
    return popoverOptionsByRoot.value[normalizeDirectoryPath(rootPath)] || []
  }

  function setPopoverOptions(rootPath, items) {
    popoverOptionsByRoot.value = {
      ...popoverOptionsByRoot.value,
      [rootPath]: Array.isArray(items) ? items : [],
    }
  }

  function hasCachedDirectory(cached) {
    return Array.isArray(cached?.items)
  }

  function isCurrentPopoverRequest(targetGeneration, requestId) {
    return isCurrentGeneration(targetGeneration) && popoverRequestId === requestId
  }

  function isLatestRootPopoverRequest(rootPath, targetGeneration, requestId) {
    return isCurrentGeneration(targetGeneration) && latestPopoverRequestIdByRoot[rootPath] === requestId
  }

  function updatePopoverState(rootPath, status, targetGeneration, requestId, payload = {}) {
    if (!isCurrentPopoverRequest(targetGeneration, requestId)) return false
    breadcrumbPopover.value = {
      visible: true,
      rootPath,
      status,
    }
    options.onDirectoryState?.({
      rootPath,
      status,
      ...payload,
    })
    return true
  }

  function buildNextWorkspaceFileState(entry) {
    const currentState = options.getWorkspaceState?.() || {}
    const existingOpenTabs = Array.isArray(currentState.openTabs) ? currentState.openTabs : []
    const relativePath = entry?.relativePath || null

    if (!relativePath || entry?.isDir) {
      return {
        activeTab: currentState.activeTab || null,
        openTabs: existingOpenTabs,
      }
    }

    return {
      selectedFile: relativePath,
      activeTab: relativePath,
      openTabs: relativePath
        ? Array.from(new Set([...existingOpenTabs, relativePath]))
        : existingOpenTabs,
    }
  }

  function bumpPendingSaveFailureRevision(relativePath) {
    if (!relativePath) return 0
    const nextRevision = (pendingSaveFailureRevisionByPath.value[relativePath] || 0) + 1
    pendingSaveFailureRevisionByPath.value = {
      ...pendingSaveFailureRevisionByPath.value,
      [relativePath]: nextRevision,
    }
    return nextRevision
  }

  function getPendingSaveFailureRevision(relativePath) {
    if (!relativePath) return 0
    return pendingSaveFailureRevisionByPath.value[relativePath] || 0
  }

  function clearPendingSaveFailure(relativePath) {
    if (!relativePath) return
    bumpPendingSaveFailureRevision(relativePath)
    if (!pendingSaveFailures.value[relativePath]) return
    const next = { ...pendingSaveFailures.value }
    delete next[relativePath]
    pendingSaveFailures.value = next
  }

  function getPendingSaveFailure(relativePath) {
    if (!relativePath) return null
    return pendingSaveFailures.value[relativePath] || null
  }

  async function saveOutgoingSnapshot(snapshot, targetGeneration) {
    const targetPath = snapshot.relativePath
    const targetRevision = bumpPendingSaveFailureRevision(targetPath)
    try {
      await snapshot.saveInBackground()
      if (!isCurrentGeneration(targetGeneration)) return
      if (getPendingSaveFailureRevision(targetPath) !== targetRevision) return
      clearPendingSaveFailure(targetPath)
    } catch (error) {
      if (!isCurrentGeneration(targetGeneration)) return
      if (getPendingSaveFailureRevision(targetPath) !== targetRevision) return
      const message = error instanceof Error ? error.message : '保存失败'
      pendingSaveFailures.value = {
        ...pendingSaveFailures.value,
        [targetPath]: {
          message,
          draftSnapshot: snapshot.draft || '',
        },
      }
      options.notifySaveFailure({
        relativePath: targetPath,
        message,
      })
    }
  }

  async function openEntry(entry) {
    const outgoing = previewSource.value?.()
    const targetGeneration = generation

    setCurrentEntry(entry)
    options.persistWorkspaceState(buildNextWorkspaceFileState(entry))
    options.updateSelectedEntry(entry)

    if (outgoing?.dirty) {
      void saveOutgoingSnapshot(outgoing, targetGeneration)
    }
  }

  async function openRelativePath(relativePath) {
    const normalizedPath = String(relativePath || '').replace(/^\/+/, '')
    if (!normalizedPath) return false

    const name = normalizedPath.split('/').filter(Boolean).pop() || normalizedPath
    await openEntry({
      key: normalizedPath,
      name,
      relativePath: normalizedPath,
      isDir: false,
      size: 0,
      updatedAt: '',
      previewKind: options.inferPreviewKind?.(name) || 'text',
    })
    return true
  }

  async function revalidateDirectory(
    rootPath,
    targetGeneration,
    requestId,
    { allowCachedFallback = false } = {},
  ) {
    try {
      const items = await options.listDirectory(rootPath)
      if (!isLatestRootPopoverRequest(rootPath, targetGeneration, requestId)) return
      setPopoverOptions(rootPath, items)
      updatePopoverState(rootPath, 'fresh', targetGeneration, requestId)
    } catch (error) {
      if (!isLatestRootPopoverRequest(rootPath, targetGeneration, requestId)) return
      if (allowCachedFallback) {
        updatePopoverState(rootPath, 'error', targetGeneration, requestId, {
          error,
        })
        return
      }
      updatePopoverState(rootPath, 'error', targetGeneration, requestId, {
        error,
      })
      throw error
    }
  }

  async function openDirectoryPopover(rootPath) {
    const normalizedRootPath = normalizeDirectoryPath(rootPath)
    const targetGeneration = generation
    const requestId = ++popoverRequestId
    latestPopoverRequestIdByRoot = {
      ...latestPopoverRequestIdByRoot,
      [normalizedRootPath]: requestId,
    }

    breadcrumbPopover.value = {
      visible: true,
      rootPath: normalizedRootPath,
      status: 'loading',
    }

    let cached = null
    try {
      cached = await options.getCachedDirectory?.(normalizedRootPath)
    } catch {
      cached = null
    }

    if (!isLatestRootPopoverRequest(normalizedRootPath, targetGeneration, requestId)) {
      return
    }

    if (hasCachedDirectory(cached)) {
      setPopoverOptions(normalizedRootPath, cached.items)
      updatePopoverState(normalizedRootPath, 'cached', targetGeneration, requestId, {
        fingerprint: cached.fingerprint || null,
      })

      queueMicrotask(() => {
        void revalidateDirectory(normalizedRootPath, targetGeneration, requestId, {
          allowCachedFallback: true,
        })
      })
      return
    }

    await revalidateDirectory(normalizedRootPath, targetGeneration, requestId)
  }

  return {
    currentEntry,
    currentPath,
    pendingSaveFailures,
    breadcrumbPopover,
    breadcrumbSegments: computed(getBreadcrumbSegments),
    clearPendingSaveFailure,
    getPendingSaveFailure,
    getPopoverOptions,
    reset,
    registerPreviewSource(factory) {
      previewSource.value = factory
      return () => {
        if (previewSource.value === factory) {
          previewSource.value = null
        }
      }
    },
    openDirectoryPopover,
    openEntry,
    openRelativePath,
  }
}
