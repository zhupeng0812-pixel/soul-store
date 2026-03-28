function normalizeParts(windowName) {
  return String(windowName || '')
    .split('|')
    .map((part) => part.trim())
}

export function isDingTalkDocsViewRuntimeName(windowName) {
  const [host, appId, viewId, isPre, addonVersion, ...rest] = normalizeParts(windowName)
  if (rest.length > 0) {
    return false
  }
  if (!host || !appId || !viewId || !isPre || !addonVersion) {
    return false
  }
  if (host !== 'workbook') {
    return false
  }
  if (!/^(0|1|true|false)$/i.test(isPre)) {
    return false
  }
  return /^\d+\.\d+\.\d+/.test(addonVersion)
}

export function initViewIfRuntimeAvailable({
  windowName = globalThis.window?.name,
  initViewImpl,
  onError,
} = {}) {
  const handleError = typeof onError === 'function' ? onError : () => {}
  if (typeof initViewImpl !== 'function') {
    return { initialized: false, skipped: true }
  }
  if (!isDingTalkDocsViewRuntimeName(windowName)) {
    return { initialized: false, skipped: true }
  }
  try {
    initViewImpl({
      onError: handleError,
    })
    return { initialized: true, skipped: false }
  } catch (error) {
    handleError(error)
    return {
      initialized: false,
      skipped: false,
    }
  }
}
