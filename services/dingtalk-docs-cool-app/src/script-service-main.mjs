import { initScript } from 'dingtalk-docs-cool-app'

import { diagnosticDetailsFromError, sendCoolAppDiagnostic } from './lib/cool-app-diagnostics.mjs'
import { bootScriptService } from './lib/script-service-bootstrap.mjs'

await sendCoolAppDiagnostic({
  stage: 'script_service_entry_loaded',
  details: {
    script_url: String(globalThis.__OPENCLAW_SCRIPT_FUNCTIONS_URL__ || ''),
  },
})

try {
  await bootScriptService({
    initScriptImpl: initScript,
    scriptUrl: globalThis.__OPENCLAW_SCRIPT_FUNCTIONS_URL__,
    onError(error) {
      void sendCoolAppDiagnostic({
        stage: 'script_service_init_error',
        details: diagnosticDetailsFromError(error),
      })
    },
  })
  await sendCoolAppDiagnostic({
    stage: 'script_service_init_completed',
    details: {
      script_url: String(globalThis.__OPENCLAW_SCRIPT_FUNCTIONS_URL__ || ''),
    },
  })
} catch (error) {
  await sendCoolAppDiagnostic({
    stage: 'script_service_boot_failed',
    details: diagnosticDetailsFromError(error, {
      script_url: String(globalThis.__OPENCLAW_SCRIPT_FUNCTIONS_URL__ || ''),
    }),
  })
  throw error
}
