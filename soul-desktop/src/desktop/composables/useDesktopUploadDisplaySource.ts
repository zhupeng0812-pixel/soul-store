import { inject, onBeforeUnmount, watch, type ComputedRef } from 'vue'
import { DesktopUploadDisplayContextKey } from '../layout/upload-display.mjs'

interface DesktopUploadDisplayState {
  visible: boolean
  progress: number
  finalizing: boolean
  uploadId: string | null
}

interface DesktopUploadDisplaySource {
  state: ComputedRef<DesktopUploadDisplayState>
  cancel: () => Promise<unknown> | unknown
}

interface DesktopUploadDisplayRegistry {
  upsert: (sourceId: string, entry: {
    visible: boolean
    progress: number
    finalizing: boolean
    disabled: boolean
    startedAt: number
    cancel: () => Promise<unknown> | unknown
  }) => void
  remove: (sourceId: string) => void
}

let nextUploadDisplaySourceId = 0

export function useDesktopUploadDisplaySource(uploadBar: DesktopUploadDisplaySource) {
  const registry = inject<DesktopUploadDisplayRegistry | null>(DesktopUploadDisplayContextKey, null)
  if (!registry) {
    return
  }

  const sourceId = `desktop-upload-display-source-${nextUploadDisplaySourceId += 1}`
  let startedAt: number | null = null

  watch(
    () => uploadBar.state.value,
    (state, previousState) => {
      if (state.visible) {
        if (
          !previousState?.visible
          || startedAt == null
          || (
            state.uploadId != null
            && previousState.uploadId !== state.uploadId
          )
        ) {
          startedAt = Date.now()
        }

        registry.upsert(sourceId, {
          visible: true,
          progress: state.progress,
          finalizing: state.finalizing,
          disabled: state.uploadId == null,
          startedAt,
          cancel: uploadBar.cancel,
        })
        return
      }

      startedAt = null
      registry.remove(sourceId)
    },
    { immediate: true },
  )

  onBeforeUnmount(() => {
    startedAt = null
    registry.remove(sourceId)
  })
}
