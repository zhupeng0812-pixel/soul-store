function requireWorkbook(dingdocsScript) {
  const workbook = dingdocsScript?.workbook
  if (!workbook) {
    throw new Error('DingdocsScript.workbook is required')
  }
  return workbook
}

function readWorkbookSheets(workbook) {
  if (typeof workbook.getSheets === 'function') {
    const sheets = workbook.getSheets()
    if (Array.isArray(sheets)) {
      return sheets.filter(Boolean)
    }
  }
  return []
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

function listWorkbookMethodNames(workbook) {
  const names = new Set()
  for (const candidate of [workbook, Object.getPrototypeOf(workbook)]) {
    if (!candidate || typeof candidate !== 'object') {
      continue
    }
    for (const key of Object.getOwnPropertyNames(candidate)) {
      if (typeof workbook?.[key] === 'function') {
        names.add(key)
      }
    }
  }
  return Array.from(names).sort()
}

function describeWorkbookLookup(workbook) {
  const sheets = readWorkbookSheets(workbook)
  const activeSheet =
    typeof workbook.getActiveSheet === 'function' ? workbook.getActiveSheet() : null
  return {
    active_sheet: readSheetName(activeSheet),
    available_sheets: sheets.map((sheet) => readSheetName(sheet)).filter(Boolean),
    workbook_methods: listWorkbookMethodNames(workbook),
  }
}

export function getWorkbookSheet(dingdocsScript, sheetName) {
  const workbook = requireWorkbook(dingdocsScript)
  const normalizedSheetName = String(sheetName || '').trim()
  if (normalizedSheetName && typeof workbook.getSheetByName === 'function') {
    const byName = workbook.getSheetByName(normalizedSheetName)
    if (byName) {
      return byName
    }
  }
  if (normalizedSheetName && typeof workbook.getSheet === 'function') {
    const byKey = workbook.getSheet(normalizedSheetName)
    if (byKey) {
      return byKey
    }
  }
  const sheets = readWorkbookSheets(workbook)
  if (normalizedSheetName) {
    const byListedName = sheets.find((sheet) => {
      if (!sheet) {
        return false
      }
      if (typeof sheet.getName === 'function') {
        return String(sheet.getName() || '').trim() === normalizedSheetName
      }
      return String(sheet.name || '').trim() === normalizedSheetName
    })
    if (byListedName) {
      return byListedName
    }
  }
  if (typeof workbook.getActiveSheet === 'function') {
    const activeSheet = workbook.getActiveSheet()
    if (activeSheet) {
      return activeSheet
    }
  }
  if (sheets.length === 1) {
    return sheets[0]
  }
  return null
}

export function requireWorkbookSheet(dingdocsScript, sheetName) {
  const workbook = requireWorkbook(dingdocsScript)
  const sheet = getWorkbookSheet(dingdocsScript, sheetName)
  if (!sheet) {
    const diagnostics = describeWorkbookLookup(workbook)
    const error = new Error(`sheet not found: ${sheetName}; diagnostics=${JSON.stringify(diagnostics)}`)
    error.code = 'sheet_not_found'
    error.details = diagnostics
    throw error
  }
  return sheet
}

export function readSheetRange(sheet, rangeA1) {
  if (!sheet || typeof sheet.getRange !== 'function') {
    const error = new Error('sheet.getRange is required')
    error.code = 'range_invalid'
    throw error
  }
  const range = sheet.getRange(rangeA1)
  if (!range || typeof range.getValues !== 'function') {
    const error = new Error(`range is invalid: ${rangeA1}`)
    error.code = 'range_invalid'
    throw error
  }
  return {
    range,
    values: range.getValues(),
  }
}

export function writeSheetRange(sheet, rangeA1, values) {
  const { range } = readSheetRange(sheet, rangeA1)
  if (typeof range.setValues !== 'function') {
    const error = new Error('range.setValues is required')
    error.code = 'range_invalid'
    throw error
  }
  range.setValues(values)
  return values
}

export function appendRowsToSheet(sheet, rows) {
  if (typeof sheet?.getRange !== 'function') {
    throw new Error('sheet.getRange is required')
  }
  const rowCount = typeof sheet.getRowCount === 'function' ? Number(sheet.getRowCount()) : 0
  const columnCount = rows[0]?.length || 0
  if (typeof sheet.insertRowsAfter === 'function') {
    sheet.insertRowsAfter(rowCount, rows.length)
  }
  const targetRange =
    rowCount > 0 && typeof sheet.getRange === 'function'
      ? sheet.getRange(rowCount + 1, 1, rows.length, columnCount)
      : null
  if (!targetRange || typeof targetRange.setValues !== 'function') {
    throw new Error('sheet append path is unavailable')
  }
  targetRange.setValues(rows)
  return rows
}

export function matrixEquals(left, right) {
  return JSON.stringify(left) === JSON.stringify(right)
}
