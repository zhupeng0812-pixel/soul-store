import { computed, onBeforeUnmount, ref } from 'vue'
import { desktopApi } from '../api/desktop'

interface DesktopUploadEventPayload {
  topic?: string
  uploadId?: string
  phase?: string
  progress?: number
}

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

export function isDesktopUploadAbortError(error: unknown) {
  if (error instanceof DOMException && error.name === 'AbortError') return true
  return error instanceof Error && (
    error.name === 'AbortError'
    || error.name === 'CanceledError'
    || /abort/i.test(error.message)
  )
}

function scheduleHideFactory(hide: () => void, delayMs: number) {
  let timer: ReturnType<typeof setTimeout> | null = null

  return {
    clear() {
      if (!timer) return
      clearTimeout(timer)
      timer = null
    },
    schedule() {
      this.clear()
      timer = setTimeout(() => {
        hide()
      }, delayMs)
    },
  }
}

export function useDesktopInlineUploadBar(options?: { hideDelayMs?: number }) {
  const hideDelayMs = options?.hideDelayMs ?? 880
  const visible = ref(false)
  const finalizing = ref(false)
  const progress = ref(0)
  const active = ref(false)
  const uploadId = ref<string | null>(null)

  function hide() {
    visible.value = false
    finalizing.value = false
    progress.value = 0
  }

  const hideController = scheduleHideFactory(hide, hideDelayMs)

  function reset(taskId: string | null = null) {
    hideController.clear()
    visible.value = true
    finalizing.value = false
    progress.value = 0
    active.value = true
    uploadId.value = taskId
  }

  function finish() {
    active.value = false
    finalizing.value = false
    progress.value = 1
    uploadId.value = null
    hideController.schedule()
  }

  function fail() {
    hideController.clear()
    active.value = false
    uploadId.value = null
    hide()
  }

  function handleCloudEvent(event: Parameters<Parameters<typeof desktopApi.cloud.onEvent>[0]>[0]) {
    if (event.type !== 'status') return
    const payload = event.payload as DesktopUploadEventPayload
    if (payload.topic !== 'upload' || !payload.uploadId || payload.uploadId !== uploadId.value) return

    const nextPhase = String(payload.phase || 'uploading')
    const nextProgress = clamp(Number(payload.progress ?? progress.value), 0, 1)

    if (nextPhase === 'uploading') {
      visible.value = true
      active.value = true
      finalizing.value = false
      progress.value = nextProgress
      return
    }

    if (nextPhase === 'finalizing') {
      visible.value = true
      active.value = true
      finalizing.value = true
      progress.value = Math.max(nextProgress, 0.96)
      return
    }

    if (nextPhase === 'completed') {
      finish()
      return
    }

    if (nextPhase === 'canceled' || nextPhase === 'error') {
      fail()
    }
  }

  const stopListening = desktopApi.cloud.onEvent(handleCloudEvent)

  async function runUpload(startUpload: () => Promise<{ uploadId: string }>) {
    if (uploadId.value) {
      await desktopApi.cloud.cancelUpload(uploadId.value).catch(() => {})
    }

    reset(null)

    try {
      const started = await startUpload()
      reset(started.uploadId)
      const result = await desktopApi.cloud.waitForUpload(started.uploadId)
      if (uploadId.value === started.uploadId || active.value) {
        finish()
      }
      return result
    } catch (error) {
      fail()
      throw error
    }
  }

  async function cancel() {
    const currentUploadId = uploadId.value
    if (!currentUploadId) {
      fail()
      return
    }
    try {
      await desktopApi.cloud.cancelUpload(currentUploadId)
    } finally {
      fail()
    }
  }

  onBeforeUnmount(() => {
    stopListening()
    hideController.clear()
    if (uploadId.value) {
      void desktopApi.cloud.cancelUpload(uploadId.value).catch(() => {})
    }
  })

  const state = computed(() => ({
    visible: visible.value,
    finalizing: finalizing.value,
    progress: progress.value,
    active: active.value,
    uploadId: uploadId.value,
  }))

  return {
    state,
    runUpload,
    cancel,
  }
}
