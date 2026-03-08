export function deriveRunState(run, events) {
  if (!run) return null
  const relatedEvents = Array.isArray(events)
    ? events.filter((item) => item && item.runId === run.runId)
    : []

  for (let index = relatedEvents.length - 1; index >= 0; index -= 1) {
    const event = relatedEvents[index]
    if (!event) continue

    switch (event.type) {
      case 'run.completed':
        return 'completed'
      case 'run.failed':
      case 'tool.failed':
        return 'failed'
      case 'tool.proposed':
        return 'tool_pending'
      case 'tool.approved':
      case 'tool.started':
        return 'running'
      case 'tool.rejected':
        return 'completed'
      case 'run.state_changed': {
        const nextState = String(event.payload?.state || '').trim()
        if (nextState) return nextState
        break
      }
      default:
        break
    }
  }

  return run.state
}
