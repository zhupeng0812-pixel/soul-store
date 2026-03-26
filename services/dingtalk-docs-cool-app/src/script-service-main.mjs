import { initScript } from 'dingtalk-docs-cool-app'

initScript({
  scriptUrl: new URL('./script-functions-entry.mjs', import.meta.url).href,
})
