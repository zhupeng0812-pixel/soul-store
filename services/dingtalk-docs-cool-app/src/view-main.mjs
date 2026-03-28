import { initView } from 'dingtalk-docs-cool-app'

import { initViewIfRuntimeAvailable } from './lib/view-init.mjs'
import { mountExecutorView } from './lib/view-runtime.mjs'

const app = document.querySelector('#app')
if (app) {
  mountExecutorView(app, {
    dingdocs: globalThis.Dingdocs,
    handoff: null,
  })

  const statusNode = app.querySelector('[data-role="status"]')
  const setStatus = (message) => {
    if (statusNode) {
      statusNode.textContent = message
    }
  }

  const result = initViewIfRuntimeAvailable({
    windowName: globalThis.window?.name,
    initViewImpl(options) {
      initView(options)
    },
    onError(error) {
      setStatus(
        error instanceof Error
          ? `DingTalk docs runtime init failed: ${error.message}`
          : `DingTalk docs runtime init failed: ${String(error)}`,
      )
    },
  })

  if (result.skipped) {
    setStatus('DingTalk docs runtime unavailable, using manual launch bootstrap mode')
  }
}
