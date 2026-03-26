import { createHandoffClient } from './handoff-client.mjs'
import { runWorkbookExecution } from './workbook-execution-runner.mjs'

function requireRegisterScript(dingdocsScript) {
  if (!dingdocsScript || typeof dingdocsScript.registerScript !== 'function') {
    throw new Error('DingdocsScript.registerScript is required')
  }
}

export function registerOpenClawScriptFunctions({
  dingdocsScript,
  clientFactory = ({ handoff }) => createHandoffClient({ handoff }),
} = {}) {
  requireRegisterScript(dingdocsScript)

  dingdocsScript.registerScript('openclaw.fetchExecutionContext', async ({ handoff }) => {
    const client = clientFactory({ handoff, dingdocsScript })
    return client.fetchExecutionContext()
  })

  dingdocsScript.registerScript('openclaw.appendExecutionEvent', async ({ handoff, event }) => {
    const client = clientFactory({ handoff, dingdocsScript })
    return client.appendExecutionEvent(event || {})
  })

  dingdocsScript.registerScript('openclaw.finishExecution', async ({ handoff, result }) => {
    const client = clientFactory({ handoff, dingdocsScript })
    return client.finishExecution(result || {})
  })

  dingdocsScript.registerScript('openclaw.prepareExecution', async ({ handoff }) => {
    const client = clientFactory({ handoff, dingdocsScript })
    const context = await client.fetchExecutionContext()
    const workbookAvailable = Boolean(dingdocsScript?.workbook)
    await client.appendExecutionEvent({
      event_type: 'executor_ready',
      level: 'info',
      message: 'OpenClaw cool app executor is ready',
      details: {
        workbook_available: workbookAvailable,
      },
    })
    return {
      ok: true,
      context,
      workbookAvailable,
    }
  })

  dingdocsScript.registerScript('openclaw.runWorkbookExecution', async ({ handoff }) => {
    const client = clientFactory({ handoff, dingdocsScript })
    const context = await client.fetchExecutionContext()
    return runWorkbookExecution({
      context,
      dingdocsScript,
      appendExecutionEvent: (event) => client.appendExecutionEvent(event || {}),
      finishExecution: (result) => client.finishExecution(result || {}),
    })
  })
}
