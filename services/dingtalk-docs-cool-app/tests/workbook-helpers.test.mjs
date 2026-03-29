import test from 'node:test'
import assert from 'node:assert/strict'

import { getWorkbookSheet, requireWorkbookSheet } from '../src/lib/workbook-helpers.mjs'

function createSheet(name) {
  return {
    name,
    getName() {
      return name
    },
  }
}

test('getWorkbookSheet falls back to active sheet when requested sheet is missing', () => {
  const activeSheet = createSheet('需求清单')
  const dingdocsScript = {
    workbook: {
      getSheetByName() {
        return null
      },
      getActiveSheet() {
        return activeSheet
      },
    },
  }

  const sheet = getWorkbookSheet(dingdocsScript, 'Sheet1')

  assert.equal(sheet, activeSheet)
})

test('getWorkbookSheet falls back to scanning workbook sheets by name when direct lookup misses', () => {
  const targetSheet = createSheet('Sheet1')
  const dingdocsScript = {
    workbook: {
      getSheetByName() {
        return null
      },
      getSheet() {
        return null
      },
      getSheets() {
        return [createSheet('需求清单'), targetSheet]
      },
    },
  }

  const sheet = getWorkbookSheet(dingdocsScript, 'Sheet1')

  assert.equal(sheet, targetSheet)
})

test('requireWorkbookSheet falls back to the only workbook sheet when requested sheet is missing', () => {
  const onlySheet = createSheet('当前工作表')
  const dingdocsScript = {
    workbook: {
      getSheetByName() {
        return null
      },
      getSheets() {
        return [onlySheet]
      },
    },
  }

  const sheet = requireWorkbookSheet(dingdocsScript, 'Sheet1')

  assert.equal(sheet, onlySheet)
})

test('requireWorkbookSheet still throws when workbook cannot resolve any sheet', () => {
  const dingdocsScript = {
    workbook: {
      getSheetByName() {
        return null
      },
      getActiveSheet() {
        return null
      },
      getSheets() {
        return [createSheet('需求清单'), createSheet('汇总')]
      },
    },
  }

  assert.throws(
    () => requireWorkbookSheet(dingdocsScript, 'Sheet1'),
    /sheet not found: Sheet1.*需求清单/,
  )
})
