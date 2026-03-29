import { computed, inject, reactive } from 'vue'

export const DesktopUploadDisplayContextKey = Symbol('DesktopUploadDisplayContext')

export function createDesktopUploadDisplayRegistry() {
  const entries = reactive(new Map())

  const current = computed(() => {
    let latest = null
    for (const entry of entries.values()) {
      if (!entry.visible) continue
      if (!latest || entry.startedAt > latest.startedAt) {
        latest = entry
      }
    }
    return latest
  })

  function upsert(sourceId, entry) {
    entries.set(sourceId, {
      ...entry,
      sourceId,
    })
  }

  function remove(sourceId) {
    entries.delete(sourceId)
  }

  async function cancelCurrent() {
    return await current.value?.cancel?.()
  }

  return {
    current,
    upsert,
    remove,
    cancelCurrent,
  }
}

export function useDesktopUploadDisplay() {
  const context = inject(DesktopUploadDisplayContextKey, null)
  if (!context) {
    throw new Error('DesktopUploadDisplayContext is not available')
  }
  return context
}
