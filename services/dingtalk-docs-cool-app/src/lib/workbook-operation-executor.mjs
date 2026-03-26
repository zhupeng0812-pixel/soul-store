import {
  appendRowsToSheet,
  matrixEquals,
  readSheetRange,
  requireWorkbookSheet,
  writeSheetRange,
} from './workbook-helpers.mjs'

function columnIndexToA1(columnIndex) {
  let current = Number(columnIndex || 0)
  let label = ''
  while (current > 0) {
    const remainder = (current - 1) % 26
    label = String.fromCharCode(65 + remainder) + label
    current = Math.floor((current - 1) / 26)
  }
  return label
}

function buildConflictResult(operation, conflictReason, message, details = {}) {
  return {
    ok: false,
    status: 'conflicted',
    conflict_reason: conflictReason,
    message,
    operation,
    details,
  }
}

export async function executeWorkbookOperation({
  dingdocsScript,
  operation,
  appendRows,
} = {}) {
  const sheet = requireWorkbookSheet(dingdocsScript, operation.sheet)

  if (operation.op === 'append_rows') {
    const headerRange = readSheetRange(sheet, `A1:${columnIndexToA1(operation.header.length)}1`)
    if (!matrixEquals(headerRange.values, [operation.header])) {
      return buildConflictResult(operation, 'header_mismatch', 'sheet header does not match expected header', {
        observed_header: headerRange.values,
      })
    }
    const runAppend = typeof appendRows === 'function' ? appendRows : (_, rows) => appendRowsToSheet(sheet, rows)
    await runAppend(operation.sheet, operation.rows)
    return {
      ok: true,
      status: 'applied',
      message: `Appended ${operation.rows.length} row(s) to ${operation.sheet}`,
      operation,
    }
  }

  if (operation.op === 'replace_range_values') {
    const { values } = readSheetRange(sheet, operation.range)
    if (!matrixEquals(values, operation.expected_values)) {
      return buildConflictResult(operation, 'stale_values', 'range values changed before apply', {
        observed_values: values,
      })
    }
    writeSheetRange(sheet, operation.range, operation.values)
    return {
      ok: true,
      status: 'applied',
      message: `Updated range ${operation.range} on ${operation.sheet}`,
      operation,
    }
  }

  throw new Error(`unsupported workbook operation: ${operation.op}`)
}
