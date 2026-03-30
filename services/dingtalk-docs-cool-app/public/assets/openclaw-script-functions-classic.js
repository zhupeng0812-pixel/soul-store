(function () {
  const DIAGNOSTIC_PATH = '/api/v1/dingtalk/docs/cool-app/diagnostics'

  function currentLocationHref() {
    try {
      return String(globalThis.location && globalThis.location.href ? globalThis.location.href : '')
    } catch {
      return ''
    }
  }

  function diagnosticUrl() {
    return new URL(DIAGNOSTIC_PATH, currentLocationHref() || 'https://cool-app.local').toString()
  }

  function normalizeError(error) {
    if (!error) {
      return null
    }
    if (error instanceof Error) {
      return {
        name: error.name,
        message: error.message,
        stack: error.stack || null,
      }
    }
    return {
      name: 'NonError',
      message: String(error),
      stack: null,
    }
  }

  async function sendDiagnostic(stage, details) {
    if (typeof fetch !== 'function') {
      return
    }
    try {
      await fetch(diagnosticUrl(), {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          stage: String(stage || '').trim() || 'unknown',
          window_name: String(globalThis.window && globalThis.window.name ? globalThis.window.name : ''),
          location_href: currentLocationHref(),
          details: details || {},
          occurred_at: new Date().toISOString(),
        }),
        keepalive: true,
      })
    } catch {
      // best-effort diagnostics only
    }
  }

  function requireValue(value, label) {
    const normalized = String(value || '').trim()
    if (!normalized) {
      throw new Error(label + ' is required')
    }
    return normalized
  }

  function bearerHeaders(token) {
    return {
      Authorization: 'Bearer ' + requireValue(token, 'handoff.token'),
      Accept: 'application/json',
      'Content-Type': 'application/json',
    }
  }

  function createHandoffClient(handoff) {
    const token = requireValue(handoff && handoff.token, 'handoff.token')
    const fetchUrl = requireValue(handoff && (handoff.fetch_url || handoff.fetchUrl), 'handoff.fetch_url')
    const appendEventUrl = requireValue(
      handoff && (handoff.append_event_url || handoff.appendEventUrl),
      'handoff.append_event_url',
    )
    const finishUrl = requireValue(handoff && (handoff.finish_url || handoff.finishUrl), 'handoff.finish_url')

    return {
      async fetchExecutionContext() {
        const response = await fetch(fetchUrl, {
          headers: {
            Authorization: 'Bearer ' + token,
            Accept: 'application/json',
          },
        })
        return response.json()
      },
      async appendExecutionEvent(event) {
        const response = await fetch(appendEventUrl, {
          method: 'POST',
          headers: bearerHeaders(token),
          body: JSON.stringify(event || {}),
        })
        return response.json()
      },
      async finishExecution(result) {
        const response = await fetch(finishUrl, {
          method: 'POST',
          headers: bearerHeaders(token),
          body: JSON.stringify(result || {}),
        })
        return response.json()
      },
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
    const fallback = String(sheet.name || '').trim()
    return fallback || null
  }

  function workbookMethods(workbook) {
    const names = new Set()
    for (const candidate of [workbook, Object.getPrototypeOf(workbook)]) {
      if (!candidate || typeof candidate !== 'object' || candidate === Object.prototype) {
        continue
      }
      for (const key of Object.getOwnPropertyNames(candidate)) {
        if (typeof workbook[key] === 'function') {
          names.add(key)
        }
      }
    }
    return Array.from(names).sort()
  }

  function inspectWorkbookRuntime(dingdocsScript) {
    const workbook = dingdocsScript && dingdocsScript.workbook
    const activeSheet =
      workbook && typeof workbook.getActiveSheet === 'function' ? workbook.getActiveSheet() : null
    const availableSheets =
      workbook && typeof workbook.getSheets === 'function'
        ? workbook.getSheets().map(readSheetName).filter(Boolean)
        : []
    return {
      workbook_available: Boolean(workbook),
      workbook_methods: workbook ? workbookMethods(workbook) : [],
      active_sheet: readSheetName(activeSheet),
      available_sheets: availableSheets,
    }
  }

  function normalizeMatrix(rows, label, nonEmpty) {
    if (!Array.isArray(rows) || (nonEmpty && rows.length === 0)) {
      throw new Error(label + ' must be a ' + (nonEmpty ? 'non-empty ' : '') + '2d array')
    }
    return rows.map(function (row, index) {
      if (!Array.isArray(row)) {
        throw new Error(label + '[' + index + '] must be a 2d array')
      }
      return row.map(function (cell) {
        return cell == null ? null : cell
      })
    })
  }

  function sameShape(left, right) {
    if (left.length !== right.length) {
      return false
    }
    return left.every(function (row, index) {
      return row.length === right[index].length
    })
  }

  function normalizeOperation(operation) {
    const op = requireValue(operation && operation.op, 'operation.op')
    if (op === 'append_rows') {
      return {
        op: op,
        sheet: requireValue(operation && operation.sheet, 'operation.sheet'),
        header: normalizeMatrix([operation && operation.header], 'operation.header', true)[0].map(function (cell) {
          return String(cell == null ? '' : cell)
        }),
        rows: normalizeMatrix(operation && operation.rows, 'operation.rows', true),
      }
    }
    if (op === 'replace_range_values') {
      const expectedValues = normalizeMatrix(
        operation && operation.expected_values,
        'operation.expected_values',
        true,
      )
      const values = normalizeMatrix(operation && operation.values, 'operation.values', true)
      if (!sameShape(expectedValues, values)) {
        throw new Error('shape mismatch between expected_values and values')
      }
      return {
        op: op,
        sheet: requireValue(operation && operation.sheet, 'operation.sheet'),
        range: requireValue(operation && operation.range, 'operation.range'),
        expected_values: expectedValues,
        values: values,
      }
    }
    throw new Error('unsupported workbook operation: ' + op)
  }

  function normalizeOperations(operations) {
    if (!Array.isArray(operations)) {
      throw new Error('operations must be an array')
    }
    return operations.map(normalizeOperation)
  }

  function getWorkbook(dingdocsScript) {
    const workbook = dingdocsScript && dingdocsScript.workbook
    if (!workbook) {
      throw new Error('DingdocsScript.workbook is required')
    }
    return workbook
  }

  function getWorkbookSheets(workbook) {
    if (typeof workbook.getSheets === 'function') {
      const result = workbook.getSheets()
      if (Array.isArray(result)) {
        return result.filter(Boolean)
      }
    }
    return []
  }

  function getWorkbookSheet(dingdocsScript, requestedName) {
    const workbook = getWorkbook(dingdocsScript)
    const name = String(requestedName || '').trim()
    if (name && typeof workbook.getSheetByName === 'function') {
      const sheet = workbook.getSheetByName(name)
      if (sheet) {
        return sheet
      }
    }
    if (name && typeof workbook.getSheet === 'function') {
      const sheet = workbook.getSheet(name)
      if (sheet) {
        return sheet
      }
    }
    const sheets = getWorkbookSheets(workbook)
    if (name) {
      const scanned = sheets.find(function (sheet) {
        return readSheetName(sheet) === name
      })
      if (scanned) {
        return scanned
      }
    }
    if (typeof workbook.getActiveSheet === 'function') {
      const active = workbook.getActiveSheet()
      if (active) {
        return active
      }
    }
    if (sheets.length === 1) {
      return sheets[0]
    }
    return null
  }

  function requireWorkbookSheet(dingdocsScript, requestedName) {
    const workbook = getWorkbook(dingdocsScript)
    const sheet = getWorkbookSheet(dingdocsScript, requestedName)
    if (!sheet) {
      const diagnostics = inspectWorkbookRuntime({ workbook: workbook })
      const error = new Error('sheet not found: ' + requestedName + '; diagnostics=' + JSON.stringify(diagnostics))
      error.code = 'sheet_not_found'
      error.details = diagnostics
      throw error
    }
    return sheet
  }

  function readRange(sheet, rangeA1) {
    if (!sheet || typeof sheet.getRange !== 'function') {
      const error = new Error('sheet.getRange is required')
      error.code = 'range_invalid'
      throw error
    }
    const range = sheet.getRange(rangeA1)
    if (!range || typeof range.getValues !== 'function') {
      const error = new Error('range is invalid: ' + rangeA1)
      error.code = 'range_invalid'
      throw error
    }
    return {
      range: range,
      values: range.getValues(),
    }
  }

  function setRangeValues(sheet, rangeA1, values) {
    const target = readRange(sheet, rangeA1).range
    if (typeof target.setValues !== 'function') {
      const error = new Error('range.setValues is required')
      error.code = 'range_invalid'
      throw error
    }
    target.setValues(values)
  }

  function columnLetter(index) {
    let current = Number(index || 0)
    let result = ''
    while (current > 0) {
      const offset = (current - 1) % 26
      result = String.fromCharCode(65 + offset) + result
      current = Math.floor((current - 1) / 26)
    }
    return result
  }

  function appendRows(sheet, rows) {
    if (typeof sheet.getRange !== 'function') {
      throw new Error('sheet.getRange is required')
    }
    const rowCount = typeof sheet.getRowCount === 'function' ? Number(sheet.getRowCount()) : 0
    const columnCount = rows[0] ? rows[0].length : 0
    if (typeof sheet.insertRowsAfter === 'function') {
      sheet.insertRowsAfter(rowCount, rows.length)
    }
    const targetRange = rowCount > 0 ? sheet.getRange(rowCount + 1, 1, rows.length, columnCount) : null
    if (!targetRange || typeof targetRange.setValues !== 'function') {
      throw new Error('sheet append path is unavailable')
    }
    targetRange.setValues(rows)
  }

  function sameValues(left, right) {
    return JSON.stringify(left) === JSON.stringify(right)
  }

  function conflict(operation, reason, message, details) {
    return {
      ok: false,
      status: 'conflicted',
      conflict_reason: reason,
      message: message,
      operation: operation,
      details: details || {},
    }
  }

  async function applyWorkbookOperation(dingdocsScript, operation) {
    const sheet = requireWorkbookSheet(dingdocsScript, operation.sheet)
    if (operation.op === 'append_rows') {
      const observedHeader = readRange(sheet, 'A1:' + columnLetter(operation.header.length) + '1').values
      if (!sameValues(observedHeader, [operation.header])) {
        return conflict(operation, 'header_mismatch', 'sheet header does not match expected header', {
          observed_header: observedHeader,
        })
      }
      appendRows(sheet, operation.rows)
      return {
        ok: true,
        status: 'applied',
        message: 'Appended ' + operation.rows.length + ' row(s) to ' + operation.sheet,
        operation: operation,
      }
    }
    if (operation.op === 'replace_range_values') {
      const observed = readRange(sheet, operation.range).values
      if (!sameValues(observed, operation.expected_values)) {
        return conflict(operation, 'stale_values', 'range values changed before apply', {
          observed_values: observed,
        })
      }
      setRangeValues(sheet, operation.range, operation.values)
      return {
        ok: true,
        status: 'applied',
        message: 'Updated range ' + operation.range + ' on ' + operation.sheet,
        operation: operation,
      }
    }
    throw new Error('unsupported workbook operation: ' + operation.op)
  }

  async function runWorkbookExecution(context, dingdocsScript, client) {
    const operations = normalizeOperations(
      (((context || {}).data || {}).execution || {}).requested_operations || [],
    )

    await client.appendExecutionEvent({
      event_type: 'execution_context_loaded',
      level: 'info',
      message: 'Loaded workbook execution context',
      details: {
        execution_id: ((((context || {}).data || {}).execution || {}).execution_id) || null,
        operation_count: operations.length,
      },
    })

    const applied = []
    for (const operation of operations) {
      const result = await applyWorkbookOperation(dingdocsScript, operation)
      if (!result.ok) {
        await client.appendExecutionEvent({
          event_type: 'conflict_detected',
          level: 'warning',
          message: result.message,
          details: result.details,
          operations: [operation],
        })
        await client.finishExecution({
          status: 'conflicted',
          conflict_reason: result.conflict_reason,
          result_summary: result.message,
          applied_operations: applied,
        })
        return {
          status: 'conflicted',
          conflict_reason: result.conflict_reason,
        }
      }
      applied.push(operation)
      await client.appendExecutionEvent({
        event_type: 'operation_applied',
        level: 'info',
        message: result.message,
        operations: [operation],
      })
    }

    await client.finishExecution({
      status: 'applied',
      result_summary: 'Applied ' + applied.length + ' workbook operation(s)',
      applied_operations: applied,
    })
    return {
      status: 'applied',
      applied_operations: applied,
    }
  }

  function requireRegisterScript(dingdocsScript) {
    if (!dingdocsScript || typeof dingdocsScript.registerScript !== 'function') {
      throw new Error('DingdocsScript.registerScript is required')
    }
  }

  function delay(ms) {
    return new Promise(function (resolve) {
      setTimeout(resolve, ms)
    })
  }

  async function waitForRegisterScript(timeoutMs, intervalMs) {
    const timeout = Number(timeoutMs || 5000)
    const interval = Number(intervalMs || 100)
    const startedAt = Date.now()
    while (Date.now() - startedAt <= timeout) {
      if (globalThis.DingdocsScript && typeof globalThis.DingdocsScript.registerScript === 'function') {
        return globalThis.DingdocsScript
      }
      await delay(interval)
    }
    throw new Error('DingdocsScript.registerScript is unavailable')
  }

  const SCRIPT_NAMES = {
    fetchExecutionContext: ['openclawFetchExecutionContext', 'openclaw.fetchExecutionContext'],
    appendExecutionEvent: ['openclawAppendExecutionEvent', 'openclaw.appendExecutionEvent'],
    finishExecution: ['openclawFinishExecution', 'openclaw.finishExecution'],
    ping: ['openclawPing'],
    inspectWorkbookRuntime: ['openclawInspectWorkbookRuntime', 'openclaw.inspectWorkbookRuntime'],
    prepareExecution: ['openclawPrepareExecution', 'openclaw.prepareExecution'],
    runWorkbookExecution: ['openclawRunWorkbookExecution', 'openclaw.runWorkbookExecution'],
  }

  function registerAliases(dingdocsScript, names, handler) {
    names.forEach(function (name) {
      dingdocsScript.registerScript(name, handler)
    })
  }

  function registerFunctions(dingdocsScript) {
    requireRegisterScript(dingdocsScript)

    registerAliases(dingdocsScript, SCRIPT_NAMES.fetchExecutionContext, async function (handoff) {
      return createHandoffClient(handoff).fetchExecutionContext()
    })

    registerAliases(dingdocsScript, SCRIPT_NAMES.appendExecutionEvent, async function (handoff, event) {
      return createHandoffClient(handoff).appendExecutionEvent(event || {})
    })

    registerAliases(dingdocsScript, SCRIPT_NAMES.finishExecution, async function (handoff, result) {
      return createHandoffClient(handoff).finishExecution(result || {})
    })

    registerAliases(dingdocsScript, SCRIPT_NAMES.ping, async function () {
      return {
        ok: true,
        name: 'openclawPing',
        diagnostics: inspectWorkbookRuntime(dingdocsScript),
      }
    })

    registerAliases(dingdocsScript, SCRIPT_NAMES.inspectWorkbookRuntime, async function () {
      return {
        ok: true,
        diagnostics: inspectWorkbookRuntime(dingdocsScript),
      }
    })

    registerAliases(dingdocsScript, SCRIPT_NAMES.prepareExecution, async function (handoff) {
      await sendDiagnostic('script_prepare_execution_invoked', {
        handoff_present: Boolean(handoff),
        handoff_token_present: Boolean(handoff && handoff.token),
      })
      const client = createHandoffClient(handoff)
      try {
        const context = await client.fetchExecutionContext()
        const diagnostics = inspectWorkbookRuntime(dingdocsScript)
        await client.appendExecutionEvent({
          event_type: 'executor_ready',
          level: 'info',
          message: 'OpenClaw cool app executor is ready',
          details: diagnostics,
        })
        await sendDiagnostic('script_prepare_execution_completed', diagnostics)
        return {
          ok: true,
          context: context,
          diagnostics: diagnostics,
        }
      } catch (error) {
        await sendDiagnostic('script_prepare_execution_failed', {
          handoff_present: Boolean(handoff),
          handoff_token_present: Boolean(handoff && handoff.token),
          error: normalizeError(error),
        })
        throw error
      }
    })

    registerAliases(dingdocsScript, SCRIPT_NAMES.runWorkbookExecution, async function (handoff) {
      const client = createHandoffClient(handoff)
      const context = await client.fetchExecutionContext()
      return runWorkbookExecution(context, dingdocsScript, client)
    })
  }

  ;(async function main() {
    await sendDiagnostic('script_functions_entry_loaded', {
      dingdocs_script_available: Boolean(globalThis.DingdocsScript),
    })
    try {
      const dingdocsScript = await waitForRegisterScript()
      await sendDiagnostic('script_functions_runtime_ready', {
        dingdocs_script_available: true,
        dingdocs_script_keys:
          dingdocsScript && typeof dingdocsScript === 'object'
            ? Object.keys(dingdocsScript).filter(Boolean).sort()
            : [],
      })
      registerFunctions(dingdocsScript)
      await sendDiagnostic('script_functions_registered', {
        dingdocs_script_available: Boolean(globalThis.DingdocsScript),
      })
    } catch (error) {
      await sendDiagnostic('script_functions_register_failed', {
        dingdocs_script_available: Boolean(globalThis.DingdocsScript),
        error: normalizeError(error),
      })
      throw error
    }
  })()
})()
