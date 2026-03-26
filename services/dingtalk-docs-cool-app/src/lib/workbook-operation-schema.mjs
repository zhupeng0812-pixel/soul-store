function requireString(value, fieldName) {
  const normalized = String(value || '').trim()
  if (!normalized) {
    throw new Error(`${fieldName} is required`)
  }
  return normalized
}

function normalizeRow(row, fieldName) {
  if (!Array.isArray(row)) {
    throw new Error(`${fieldName} must be a 2d array`)
  }
  return row.map((cell) => cell ?? null)
}

function normalizeMatrix(value, fieldName) {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error(`${fieldName} must be a non-empty 2d array`)
  }
  return value.map((row, index) => normalizeRow(row, `${fieldName}[${index}]`))
}

function matrixShape(matrix) {
  return matrix.map((row) => row.length)
}

function sameShape(left, right) {
  if (left.length !== right.length) {
    return false
  }
  return left.every((row, index) => row.length === right[index].length)
}

export function normalizeWorkbookOperation(item) {
  const op = requireString(item?.op, 'operation.op')
  if (op === 'append_rows') {
    const header = normalizeMatrix([item?.header], 'operation.header')[0].map((cell) => String(cell ?? ''))
    const rows = normalizeMatrix(item?.rows, 'operation.rows')
    return {
      op,
      sheet: requireString(item?.sheet, 'operation.sheet'),
      header,
      rows,
      description: item?.description ? String(item.description) : null,
    }
  }
  if (op === 'replace_range_values') {
    const expectedValues = normalizeMatrix(item?.expected_values, 'operation.expected_values')
    const values = normalizeMatrix(item?.values, 'operation.values')
    if (!sameShape(expectedValues, values)) {
      throw new Error('shape mismatch between expected_values and values')
    }
    return {
      op,
      sheet: requireString(item?.sheet, 'operation.sheet'),
      range: requireString(item?.range, 'operation.range'),
      expected_values: expectedValues,
      values,
      description: item?.description ? String(item.description) : null,
    }
  }
  throw new Error(`unsupported workbook operation: ${op}`)
}

export function normalizeWorkbookOperations(items) {
  if (!Array.isArray(items)) {
    throw new Error('operations must be an array')
  }
  return items.map((item) => normalizeWorkbookOperation(item))
}

export function getMatrixShape(value) {
  return matrixShape(value)
}
