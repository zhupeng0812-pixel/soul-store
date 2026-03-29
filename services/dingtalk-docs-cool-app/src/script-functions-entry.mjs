import { diagnosticDetailsFromError, sendCoolAppDiagnostic } from './lib/cool-app-diagnostics.mjs'
import { registerOpenClawScriptFunctions } from './lib/script-service-registry.mjs'

await sendCoolAppDiagnostic({
  stage: 'script_functions_entry_loaded',
  details: {
    dingdocs_script_available: Boolean(globalThis.DingdocsScript),
  },
})

try {
  registerOpenClawScriptFunctions({
    dingdocsScript: globalThis.DingdocsScript,
  })
  await sendCoolAppDiagnostic({
    stage: 'script_functions_registered',
    details: {
      dingdocs_script_available: Boolean(globalThis.DingdocsScript),
    },
  })
} catch (error) {
  await sendCoolAppDiagnostic({
    stage: 'script_functions_register_failed',
    details: diagnosticDetailsFromError(error, {
      dingdocs_script_available: Boolean(globalThis.DingdocsScript),
    }),
  })
  throw error
}
