function requireWorkbook(dingdocsScript) {
  const workbook = dingdocsScript?.workbook
  if (!workbook) {
    throw new Error('DingdocsScript.workbook is required')
  }
  return workbook
}

export function getWorkbookSheet(dingdocsScript, sheetName) {
  const workbook = requireWorkbook(dingdocsScript)
  if (typeof workbook.getSheetByName === 'function') {
    return workbook.getSheetByName(sheetName)
  }
  return null
}

export function requireWorkbookSheet(dingdocsScript, sheetName) {
  const sheet = getWorkbookSheet(dingdocsScript, sheetName)
  if (!sheet) {
    const error = new Error(`sheet not found: ${sheetName}`)
    error.code = 'sheet_not_found'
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
