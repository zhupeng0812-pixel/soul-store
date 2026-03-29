import { computed, inject, reactive } from 'vue'

export const DesktopUploadDisplayContextKey = Symbol('DesktopUploadDisplayContext')

export function createDesktopUploadDisplayRegistry() {
  const entries = reactive(new Map())
  let nextEntryOrder = 0

  const current = computed(() => {
    let latest = null
    for (const entry of entries.values()) {
      if (!entry.visible) continue
      if (
        !latest
        || entry.startedAt > latest.startedAt
        || (
          entry.startedAt === latest.startedAt
          && entry.order > latest.order
        )
      ) {
        latest = entry
      }
    }
    return latest
  })

  function upsert(sourceId, entry) {
    const previousEntry = entries.get(sourceId)
    const order = (
      previousEntry?.startedAt === entry.startedAt
        ? previousEntry.order
        : nextEntryOrder += 1
    )

    entries.set(sourceId, {
      ...entry,
      order,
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
