import { createHandoffClient } from './handoff-client.mjs'
import { diagnosticDetailsFromError, sendCoolAppDiagnostic } from './cool-app-diagnostics.mjs'
import { runWorkbookExecution } from './workbook-execution-runner.mjs'

const SCRIPT_NAMES = {
  fetchExecutionContext: ['openclawFetchExecutionContext', 'openclaw.fetchExecutionContext'],
  appendExecutionEvent: ['openclawAppendExecutionEvent', 'openclaw.appendExecutionEvent'],
  finishExecution: ['openclawFinishExecution', 'openclaw.finishExecution'],
  ping: ['openclawPing'],
  inspectWorkbookRuntime: ['openclawInspectWorkbookRuntime', 'openclaw.inspectWorkbookRuntime'],
  prepareExecution: ['openclawPrepareExecution', 'openclaw.prepareExecution'],
  runWorkbookExecution: ['openclawRunWorkbookExecution', 'openclaw.runWorkbookExecution'],
}

function requireRegisterScript(dingdocsScript) {
  if (!dingdocsScript || typeof dingdocsScript.registerScript !== 'function') {
    throw new Error('DingdocsScript.registerScript is required')
  }
}

function registerScriptAliases(dingdocsScript, names, handler) {
  for (const name of names) {
    dingdocsScript.registerScript(name, handler)
  }
}

function readSheetName(sheet) {
  if (!sheet) {
    return null
  }
  if (typeof sheet.getName === 'function') {
    const name = String(sheet.getName() || '').trim()
    return name || null
  }
  const name = String(sheet.name || '').trim()
  return name || null
}

function listFunctionNames(target) {
  const names = new Set()
  for (const candidate of [target, Object.getPrototypeOf(target)]) {
    if (!candidate || typeof candidate !== 'object' || candidate === Object.prototype) {
      continue
    }
    for (const key of Object.getOwnPropertyNames(candidate)) {
      if (typeof target?.[key] === 'function') {
        names.add(key)
      }
    }
  }
  return Array.from(names).sort()
}

function inspectWorkbookRuntime(dingdocsScript) {
  const workbook = dingdocsScript?.workbook
  const activeSheet =
    workbook && typeof workbook.getActiveSheet === 'function' ? workbook.getActiveSheet() : null
  const availableSheets =
    workbook && typeof workbook.getSheets === 'function'
      ? workbook
          .getSheets()
          .map((sheet) => readSheetName(sheet))
          .filter(Boolean)
      : []
  return {
    workbook_available: Boolean(workbook),
    workbook_methods: workbook ? listFunctionNames(workbook) : [],
    active_sheet: readSheetName(activeSheet),
    available_sheets: availableSheets,
  }
}

export function registerOpenClawScriptFunctions({
  dingdocsScript,
  clientFactory = ({ handoff }) => createHandoffClient({ handoff }),
} = {}) {
  requireRegisterScript(dingdocsScript)

  registerScriptAliases(dingdocsScript, SCRIPT_NAMES.fetchExecutionContext, async ({ handoff }) => {
    const client = clientFactory({ handoff, dingdocsScript })
    return client.fetchExecutionContext()
  })

  registerScriptAliases(dingdocsScript, SCRIPT_NAMES.appendExecutionEvent, async ({ handoff, event }) => {
    const client = clientFactory({ handoff, dingdocsScript })
    return client.appendExecutionEvent(event || {})
  })

  registerScriptAliases(dingdocsScript, SCRIPT_NAMES.finishExecution, async ({ handoff, result }) => {
    const client = clientFactory({ handoff, dingdocsScript })
    return client.finishExecution(result || {})
  })

  registerScriptAliases(dingdocsScript, SCRIPT_NAMES.ping, async () => {
    return {
      ok: true,
      name: 'openclawPing',
      diagnostics: inspectWorkbookRuntime(dingdocsScript),
    }
  })

  registerScriptAliases(dingdocsScript, SCRIPT_NAMES.inspectWorkbookRuntime, async () => {
    return {
      ok: true,
      diagnostics: inspectWorkbookRuntime(dingdocsScript),
    }
  })

  registerScriptAliases(dingdocsScript, SCRIPT_NAMES.prepareExecution, async ({ handoff }) => {
    await sendCoolAppDiagnostic({
      stage: 'script_prepare_execution_invoked',
      details: {
        handoff_present: Boolean(handoff),
        handoff_token_present: Boolean(handoff?.token),
      },
    })
    const client = clientFactory({ handoff, dingdocsScript })
    try {
      const context = await client.fetchExecutionContext()
      const diagnostics = inspectWorkbookRuntime(dingdocsScript)
      await client.appendExecutionEvent({
        event_type: 'executor_ready',
        level: 'info',
        message: 'OpenClaw cool app executor is ready',
        details: diagnostics,
      })
      await sendCoolAppDiagnostic({
        stage: 'script_prepare_execution_completed',
        details: diagnostics,
      })
      return {
        ok: true,
        context,
        diagnostics,
      }
    } catch (error) {
      await sendCoolAppDiagnostic({
        stage: 'script_prepare_execution_failed',
        details: diagnosticDetailsFromError(error, {
          handoff_present: Boolean(handoff),
          handoff_token_present: Boolean(handoff?.token),
        }),
      })
      throw error
    }
  })

  registerScriptAliases(dingdocsScript, SCRIPT_NAMES.runWorkbookExecution, async ({ handoff }) => {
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
