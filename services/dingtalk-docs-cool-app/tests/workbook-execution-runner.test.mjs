import test from 'node:test'
import assert from 'node:assert/strict'

import { runWorkbookExecution } from '../src/lib/workbook-execution-runner.mjs'

function createWorkbookStub() {
  const cells = new Map([
    ['A1:C1', [['任务', '负责人', '状态']]],
    ['B2:C3', [['张三', '待开始'], ['李四', '待确认']]],
  ])
  const writes = []
  const appendedRows = []
  const sheet = {
    getRange(a1) {
      return {
        getValues() {
          return structuredClone(cells.get(a1) || [])
        },
        setValues(values) {
          writes.push({ range: a1, values: structuredClone(values) })
          cells.set(a1, structuredClone(values))
        },
      }
    },
  }
  return {
    workbook: {
      getSheetByName(name) {
        return name === '需求清单' ? sheet : null
      },
    },
    appendRows(name, rows) {
      appendedRows.push({ sheet: name, rows: structuredClone(rows) })
    },
    writes,
    appendedRows,
  }
}

test('runWorkbookExecution applies append_rows and replace_range_values and records events', async () => {
  const events = []
  const finishes = []
  const context = {
    data: {
      execution: {
        execution_id: 'docexec-001',
        requested_operations: [
          {
            op: 'append_rows',
            sheet: '需求清单',
            header: ['任务', '负责人', '状态'],
            rows: [['新增任务', '王五', '待开始']],
          },
          {
            op: 'replace_range_values',
            sheet: '需求清单',
            range: 'B2:C3',
            expected_values: [['张三', '待开始'], ['李四', '待确认']],
            values: [['张三', '已完成'], ['李四', '进行中']],
          },
        ],
      },
    },
  }
  const stub = createWorkbookStub()

  const result = await runWorkbookExecution({
    context,
    dingdocsScript: { workbook: stub.workbook },
    appendExecutionEvent: async (payload) => {
      events.push(payload)
      return { ok: true, data: { sequence_no: events.length } }
    },
    finishExecution: async (payload) => {
      finishes.push(payload)
      return { ok: true, data: payload }
    },
    appendRows: stub.appendRows,
  })

  assert.equal(result.status, 'applied')
  assert.deepEqual(stub.appendedRows[0], {
    sheet: '需求清单',
    rows: [['新增任务', '王五', '待开始']],
  })
  assert.deepEqual(stub.writes[0], {
    range: 'B2:C3',
    values: [['张三', '已完成'], ['李四', '进行中']],
  })
  assert.equal(events[0].event_type, 'execution_context_loaded')
  assert.equal(events[1].event_type, 'operation_applied')
  assert.equal(events[2].event_type, 'operation_applied')
  assert.equal(finishes[0].status, 'applied')
})

test('runWorkbookExecution finishes conflicted on stale range values', async () => {
  const finishes = []
  const context = {
    data: {
      execution: {
        execution_id: 'docexec-002',
        requested_operations: [
          {
            op: 'replace_range_values',
            sheet: '需求清单',
            range: 'B2:C3',
            expected_values: [['张三', '待开始'], ['李四', '待确认']],
            values: [['张三', '已完成'], ['李四', '进行中']],
          },
        ],
      },
    },
  }
  const stub = createWorkbookStub()
  stub.workbook.getSheetByName('需求清单').getRange('B2:C3').setValues([
    ['张三', '已完成'],
    ['李四', '待确认'],
  ])

  const result = await runWorkbookExecution({
    context,
    dingdocsScript: { workbook: stub.workbook },
    appendExecutionEvent: async () => ({ ok: true }),
    finishExecution: async (payload) => {
      finishes.push(payload)
      return { ok: true, data: payload }
    },
    appendRows: stub.appendRows,
  })

  assert.equal(result.status, 'conflicted')
  assert.equal(result.conflict_reason, 'stale_values')
  assert.equal(finishes[0].status, 'conflicted')
  assert.equal(finishes[0].conflict_reason, 'stale_values')
})
