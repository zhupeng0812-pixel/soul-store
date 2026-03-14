/**
 * JSON 格式化 Web Worker
 * 在独立线程中执行 JSON.parse + JSON.stringify，避免大文件阻塞主线程 UI
 */
self.onmessage = (e: MessageEvent<{ content: string }>) => {
  try {
    const formatted = JSON.stringify(JSON.parse(e.data.content), null, 2)
    self.postMessage({ ok: true, result: formatted })
  } catch (err) {
    self.postMessage({ ok: false, error: String(err) })
  }
}
