import { normalizeWorkbookOperations } from './workbook-operation-schema.mjs'
import { executeWorkbookOperation } from './workbook-operation-executor.mjs'

export async function runWorkbookExecution({
  context,
  dingdocsScript,
  appendExecutionEvent,
  finishExecution,
  appendRows,
} = {}) {
  const requestedOperations = normalizeWorkbookOperations(context?.data?.execution?.requested_operations || [])

  await appendExecutionEvent({
    event_type: 'execution_context_loaded',
    level: 'info',
    message: 'Loaded workbook execution context',
    details: {
      execution_id: context?.data?.execution?.execution_id || null,
      operation_count: requestedOperations.length,
    },
  })

  const appliedOperations = []
  for (const operation of requestedOperations) {
    const result = await executeWorkbookOperation({
      dingdocsScript,
      operation,
      appendRows,
    })
    if (!result.ok) {
      await appendExecutionEvent({
        event_type: 'conflict_detected',
        level: 'warning',
        message: result.message,
        details: result.details,
        operations: [operation],
      })
      const finishPayload = {
        status: 'conflicted',
        conflict_reason: result.conflict_reason,
        result_summary: result.message,
        applied_operations: appliedOperations,
      }
      await finishExecution(finishPayload)
      return {
        status: 'conflicted',
        conflict_reason: result.conflict_reason,
      }
    }

    appliedOperations.push(operation)
    await appendExecutionEvent({
      event_type: 'operation_applied',
      level: 'info',
      message: result.message,
      operations: [operation],
    })
  }

  const finishPayload = {
    status: 'applied',
    result_summary: `Applied ${appliedOperations.length} workbook operation(s)`,
    applied_operations: appliedOperations,
  }
  await finishExecution(finishPayload)
  return {
    status: 'applied',
    applied_operations: appliedOperations,
  }
}
