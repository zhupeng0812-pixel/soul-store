import { createHandoffClient } from './handoff-client.mjs'

function decodeBase64Url(value) {
  const normalized = String(value || '').replace(/-/g, '+').replace(/_/g, '/')
  const padding = normalized.length % 4 === 0 ? '' : '='.repeat(4 - (normalized.length % 4))
  return JSON.parse(Buffer.from(`${normalized}${padding}`, 'base64').toString('utf8'))
}

export function readHandoffFromUrl(urlLike) {
  const source = typeof urlLike === 'string' ? new URL(urlLike, 'https://cool-app.local') : urlLike
  const params = source.searchParams
  const encoded = params.get('handoff')
  if (encoded) {
    return decodeBase64Url(encoded)
  }
  return {
    token: params.get('token'),
    fetchUrl: params.get('fetch_url'),
    appendEventUrl: params.get('append_event_url'),
    finishUrl: params.get('finish_url'),
  }
}

function setStatus(container, message) {
  const status = container.querySelector('[data-role="status"]')
  if (status) {
    status.textContent = message
  }
}

function setOutput(container, payload) {
  const output = container.querySelector('[data-role="output"]')
  if (output) {
    output.textContent = JSON.stringify(payload, null, 2)
  }
}

async function callScriptRunner(dingdocs, name, payload) {
  const runner = dingdocs?.script?.run
  if (typeof runner !== 'function') {
    return null
  }
  return runner(name, payload)
}

export function mountExecutorView(container, { handoff, dingdocs } = {}) {
  const resolvedHandoff = handoff || readHandoffFromUrl(globalThis.location)
  const directClient = createHandoffClient({ handoff: resolvedHandoff })

  container.innerHTML = `
    <section class="executor-shell">
      <header>
        <h1>OpenClaw DingTalk Docs Executor</h1>
        <p data-role="status">Ready</p>
      </header>
      <div class="actions">
        <button data-action="load-context" type="button">Load Context</button>
        <button data-action="prepare-execution" type="button">Prepare Execution</button>
        <button data-action="run-workbook-execution" type="button">Run Workbook Execution</button>
      </div>
      <pre data-role="output">{}</pre>
    </section>
  `

  container.querySelector('[data-action="load-context"]')?.addEventListener('click', async () => {
    setStatus(container, 'Loading execution context...')
    const payload =
      (await callScriptRunner(dingdocs, 'openclaw.fetchExecutionContext', { handoff: resolvedHandoff })) ||
      (await directClient.fetchExecutionContext())
    setOutput(container, payload)
    setStatus(container, 'Execution context loaded')
  })

  container.querySelector('[data-action="prepare-execution"]')?.addEventListener('click', async () => {
    setStatus(container, 'Preparing execution...')
    const payload =
      (await callScriptRunner(dingdocs, 'openclaw.prepareExecution', { handoff: resolvedHandoff })) ||
      (await directClient.appendExecutionEvent({
        event_type: 'executor_ready',
        level: 'info',
        message: 'OpenClaw cool app executor is ready',
      }))
    setOutput(container, payload)
    setStatus(container, 'Executor prepared')
  })

  container.querySelector('[data-action="run-workbook-execution"]')?.addEventListener('click', async () => {
    setStatus(container, 'Running workbook execution...')
    const payload = await callScriptRunner(dingdocs, 'openclaw.runWorkbookExecution', {
      handoff: resolvedHandoff,
    })
    setOutput(container, payload)
    setStatus(container, 'Workbook execution finished')
  })
}
