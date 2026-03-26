import test from 'node:test'
import assert from 'node:assert/strict'

import {
  normalizeWorkbookOperation,
  normalizeWorkbookOperations,
} from '../src/lib/workbook-operation-schema.mjs'

test('normalizeWorkbookOperation preserves append_rows shape', () => {
  const normalized = normalizeWorkbookOperation({
    op: 'append_rows',
    sheet: '需求清单',
    header: ['任务', '负责人', '状态'],
    rows: [['整理接口文档', '张三', '待开始']],
  })

  assert.deepEqual(normalized, {
    op: 'append_rows',
    sheet: '需求清单',
    header: ['任务', '负责人', '状态'],
    rows: [['整理接口文档', '张三', '待开始']],
    description: null,
  })
})

test('normalizeWorkbookOperation rejects replace_range_values shape mismatch', () => {
  assert.throws(
    () =>
      normalizeWorkbookOperation({
        op: 'replace_range_values',
        sheet: '需求清单',
        range: 'B2:C3',
        expected_values: [['张三', '待开始']],
        values: [
          ['张三', '已完成'],
          ['李四', '进行中'],
        ],
      }),
    /shape mismatch/i,
  )
})

test('normalizeWorkbookOperations rejects unsupported operations', () => {
  assert.throws(
    () =>
      normalizeWorkbookOperations([
        {
          op: 'append',
          content: 'not workbook',
        },
      ]),
    /unsupported workbook operation/i,
  )
})
