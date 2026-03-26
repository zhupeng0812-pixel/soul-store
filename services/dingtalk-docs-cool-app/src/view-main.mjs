import { initView } from 'dingtalk-docs-cool-app'

import { mountExecutorView } from './lib/view-runtime.mjs'

initView()

const app = document.querySelector('#app')
if (app) {
  mountExecutorView(app, {
    dingdocs: globalThis.Dingdocs,
    handoff: null,
  })
}
