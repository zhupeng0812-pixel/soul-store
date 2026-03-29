import { computed, ref, shallowRef } from 'vue'

import { buildFileBreadcrumbSegments } from '../utils/file-breadcrumbs.mjs'

export function createDesktopFileNavigationController(options) {
  const currentEntry = shallowRef(null)
  const currentPath = ref(null)
  const previewSource = shallowRef(null)
  const pendingSaveFailures = ref({})
  const breadcrumbPopover = ref({
    visible: false,
    anchorPath: null,
    rootPath: null,
    activePath: null,
    status: 'idle',
  })
  const popoverOptionsByRoot = ref({})
  const popoverStatusByRoot = ref({})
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
      anchorPath: null,
      rootPath: null,
      activePath: null,
      status: 'idle',
    }
    popoverOptionsByRoot.value = {}
    popoverStatusByRoot.value = {}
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

  function getParentDirectory(relativePath) {
    const parts = normalizeDirectoryPath(relativePath).split('/').filter(Boolean)
    parts.pop()
    return parts.join('/')
  }

  function getPopoverOptions(rootPath) {
    return popoverOptionsByRoot.value[normalizeDirectoryPath(rootPath)] || []
  }

  function getDirectoryStatus(rootPath) {
    const normalizedRootPath = normalizeDirectoryPath(rootPath)
    return popoverStatusByRoot.value[normalizedRootPath] || 'idle'
  }

  function setPopoverOptions(rootPath, items, status) {
    const normalizedRootPath = normalizeDirectoryPath(rootPath)
    popoverOptionsByRoot.value = {
      ...popoverOptionsByRoot.value,
      [normalizedRootPath]: Array.isArray(items) ? items : [],
    }
    if (status) {
      popoverStatusByRoot.value = {
        ...popoverStatusByRoot.value,
        [normalizedRootPath]: status,
      }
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

  function updatePopoverState(branchPath, status, targetGeneration, requestId, payload = {}, nextState = {}) {
    if (!isCurrentPopoverRequest(targetGeneration, requestId)) return false
    breadcrumbPopover.value = {
      ...breadcrumbPopover.value,
      visible: true,
      ...nextState,
      status,
    }
    popoverStatusByRoot.value = {
      ...popoverStatusByRoot.value,
      [branchPath]: status,
    }
    options.onDirectoryState?.({
      rootPath: branchPath,
      status,
      ...payload,
    })
    return true
  }

  function closeDirectoryPopover() {
    popoverRequestId += 1
    breadcrumbPopover.value = {
      visible: false,
      anchorPath: null,
      rootPath: null,
      activePath: null,
      status: 'idle',
    }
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
    branchPath,
    targetGeneration,
    requestId,
    popoverState,
    { allowCachedFallback = false } = {},
  ) {
    try {
      const items = await options.listDirectory(branchPath)
      if (!isLatestRootPopoverRequest(branchPath, targetGeneration, requestId)) return
      setPopoverOptions(branchPath, items, 'fresh')
      updatePopoverState(branchPath, 'fresh', targetGeneration, requestId, {}, popoverState)
    } catch (error) {
      if (!isLatestRootPopoverRequest(branchPath, targetGeneration, requestId)) return
      if (allowCachedFallback) {
        updatePopoverState(branchPath, 'error', targetGeneration, requestId, {
          error,
        }, popoverState)
        return
      }
      updatePopoverState(branchPath, 'error', targetGeneration, requestId, {
        error,
      }, popoverState)
      throw error
    }
  }

  async function loadDirectoryBranch(rootPath, loadOptions = {}) {
    const normalizedRootPath = normalizeDirectoryPath(rootPath)
    const hasVisiblePopover = breadcrumbPopover.value.visible
    const hasPopoverRootContext = hasVisiblePopover && (
      breadcrumbPopover.value.anchorPath !== breadcrumbPopover.value.activePath
      || breadcrumbPopover.value.rootPath !== breadcrumbPopover.value.activePath
    )
    const anchorPath = normalizeDirectoryPath(
      loadOptions.anchorPath
      ?? (hasPopoverRootContext ? breadcrumbPopover.value.anchorPath : normalizedRootPath)
      ?? normalizedRootPath,
    )
    const nextRootPath = normalizeDirectoryPath(
      loadOptions.rootPath
      ?? (hasPopoverRootContext ? breadcrumbPopover.value.rootPath : normalizedRootPath)
      ?? normalizedRootPath,
    )
    const nextActivePath = normalizeDirectoryPath(loadOptions.activePath ?? normalizedRootPath)
    const targetGeneration = generation
    const requestId = ++popoverRequestId
    latestPopoverRequestIdByRoot = {
      ...latestPopoverRequestIdByRoot,
      [normalizedRootPath]: requestId,
    }
    const popoverState = {
      anchorPath,
      rootPath: nextRootPath,
      activePath: nextActivePath,
    }

    breadcrumbPopover.value = {
      visible: true,
      ...popoverState,
      status: 'loading',
    }
    popoverStatusByRoot.value = {
      ...popoverStatusByRoot.value,
      [normalizedRootPath]: 'loading',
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
      setPopoverOptions(normalizedRootPath, cached.items, 'cached')
      updatePopoverState(normalizedRootPath, 'cached', targetGeneration, requestId, {
        fingerprint: cached.fingerprint || null,
      }, popoverState)

      queueMicrotask(() => {
        void revalidateDirectory(normalizedRootPath, targetGeneration, requestId, {
          ...popoverState,
        }, {
          allowCachedFallback: true,
        })
      })
      return
    }

    await revalidateDirectory(normalizedRootPath, targetGeneration, requestId, popoverState)
  }

  return {
    currentEntry,
    currentPath,
    pendingSaveFailures,
    breadcrumbPopover,
    breadcrumbSegments: computed(getBreadcrumbSegments),
    clearPendingSaveFailure,
    closeDirectoryPopover,
    getDirectoryStatus,
    getPendingSaveFailure,
    getPopoverOptions,
    loadDirectoryBranch,
    reset,
    registerPreviewSource(factory) {
      previewSource.value = factory
      return () => {
        if (previewSource.value === factory) {
          previewSource.value = null
        }
      }
    },
    openDirectoryPopover(rootPath) {
      const anchorPath = normalizeDirectoryPath(rootPath)
      const siblingRootPath = getParentDirectory(anchorPath)
      return loadDirectoryBranch(siblingRootPath, {
        anchorPath,
        rootPath: siblingRootPath,
        activePath: siblingRootPath,
      })
    },
    openEntry,
    openRelativePath,
  }
}
