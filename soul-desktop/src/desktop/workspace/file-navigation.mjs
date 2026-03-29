import { computed, ref, shallowRef } from 'vue'

import { buildFileBreadcrumbSegments } from '../utils/file-breadcrumbs.mjs'

export function createDesktopFileNavigationController(options) {
  const currentEntry = shallowRef(null)
  const currentPath = ref(null)
  const previewSource = shallowRef(null)
  const pendingSaveFailures = ref({})
  let generation = 0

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

  function buildNextWorkspaceFileState(relativePath) {
    const currentState = options.getWorkspaceState?.() || {}
    const existingOpenTabs = Array.isArray(currentState.openTabs) ? currentState.openTabs : []

    return {
      selectedFile: relativePath,
      activeTab: relativePath,
      openTabs: relativePath
        ? Array.from(new Set([...existingOpenTabs, relativePath]))
        : existingOpenTabs,
    }
  }

  function clearPendingSaveFailure(relativePath) {
    if (!relativePath || !pendingSaveFailures.value[relativePath]) return
    const next = { ...pendingSaveFailures.value }
    delete next[relativePath]
    pendingSaveFailures.value = next
  }

  async function saveOutgoingSnapshot(snapshot, targetGeneration) {
    try {
      await snapshot.saveInBackground()
      if (!isCurrentGeneration(targetGeneration)) return
      clearPendingSaveFailure(snapshot.relativePath)
    } catch (error) {
      if (!isCurrentGeneration(targetGeneration)) return
      const message = error instanceof Error ? error.message : '保存失败'
      pendingSaveFailures.value = {
        ...pendingSaveFailures.value,
        [snapshot.relativePath]: {
          message,
          draftSnapshot: snapshot.draft || '',
        },
      }
      options.notifySaveFailure({
        relativePath: snapshot.relativePath,
        message,
      })
    }
  }

  async function openEntry(entry) {
    const outgoing = previewSource.value?.()
    const targetGeneration = generation

    setCurrentEntry(entry)
    const nextPath = currentPath.value
    options.persistWorkspaceState(buildNextWorkspaceFileState(nextPath))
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

  return {
    currentEntry,
    currentPath,
    pendingSaveFailures,
    breadcrumbSegments: computed(getBreadcrumbSegments),
    reset,
    registerPreviewSource(factory) {
      previewSource.value = factory
      return () => {
        if (previewSource.value === factory) {
          previewSource.value = null
        }
      }
    },
    openEntry,
    openRelativePath,
  }
}
