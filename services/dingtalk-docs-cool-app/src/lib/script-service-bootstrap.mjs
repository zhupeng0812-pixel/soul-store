export async function bootScriptService({
  initScriptImpl,
  scriptUrl,
  onError,
} = {}) {
  if (typeof initScriptImpl !== 'function') {
    throw new Error('initScript implementation is required')
  }
  if (!String(scriptUrl || '').trim()) {
    throw new Error('script service scriptUrl is required')
  }
  return initScriptImpl({
    scriptUrl,
    onError,
  })
}
