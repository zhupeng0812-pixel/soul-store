import { registerOpenClawScriptFunctions } from './lib/script-service-registry.mjs'

registerOpenClawScriptFunctions({
  dingdocsScript: globalThis.DingdocsScript,
})
