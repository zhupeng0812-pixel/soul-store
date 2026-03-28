import { createHandoffClient } from './handoff-client.mjs'

const DEFAULT_LAUNCH_EXCHANGE_PATH = '/api/v1/dingtalk/docs/cool-app/launches/exchange'

function toUrl(urlLike) {
  return typeof urlLike === 'string' ? new URL(urlLike, 'https://cool-app.local') : urlLike
}

function decodeBase64ToUtf8(value) {
  if (typeof globalThis.atob === 'function') {
    const binary = globalThis.atob(value)
    const bytes = Uint8Array.from(binary, (char) => char.charCodeAt(0))
    return new TextDecoder().decode(bytes)
  }
  if (typeof Buffer !== 'undefined') {
    return Buffer.from(value, 'base64').toString('utf8')
  }
  throw new Error('base64 decoder is not available')
}

function decodeBase64Url(value) {
  const normalized = String(value || '').replace(/-/g, '+').replace(/_/g, '/')
  const padding = normalized.length % 4 === 0 ? '' : '='.repeat(4 - (normalized.length % 4))
  return JSON.parse(decodeBase64ToUtf8(`${normalized}${padding}`))
}

function buildLaunchExchangeUrl(urlLike) {
  const source = toUrl(urlLike)
  return new URL(DEFAULT_LAUNCH_EXCHANGE_PATH, source).toString()
}

export function readHandoffFromUrl(urlLike) {
  const source = toUrl(urlLike)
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

export function readExecutorBootstrapFromUrl(urlLike) {
  const source = toUrl(urlLike)
  const launchToken = String(source.searchParams.get('launch_token') || '').trim()
  if (launchToken) {
    return {
      launchToken,
      exchangeUrl: buildLaunchExchangeUrl(source),
      handoff: null,
    }
  }
  return {
    launchToken: null,
    exchangeUrl: null,
    handoff: readHandoffFromUrl(source),
  }
}

export function readExecutorBootstrapFromInput(inputValue, urlLike = globalThis.location) {
  const rawValue = String(inputValue || '').trim()
  if (!rawValue) {
    return {
      launchToken: null,
      exchangeUrl: null,
      handoff: null,
    }
  }
  if (/^[a-z][a-z0-9+.-]*:\/\//i.test(rawValue)) {
    const bootstrap = readExecutorBootstrapFromUrl(rawValue)
    if (bootstrap.launchToken || String(bootstrap.handoff?.token || '').trim()) {
      return bootstrap
    }
  }
  return {
    launchToken: rawValue,
    exchangeUrl: buildLaunchExchangeUrl(urlLike),
    handoff: null,
  }
}

async function requestJson(fetchImpl, url, options) {
  const response = await fetchImpl(url, options)
  if (typeof response?.json !== 'function') {
    throw new Error('executor gateway response is missing json()')
  }
  return response.json()
}

export async function exchangeLaunchToken({
  launchToken,
  exchangeUrl,
  fetchImpl = globalThis.fetch,
} = {}) {
  if (typeof fetchImpl !== 'function') {
    throw new Error('fetch implementation is required')
  }
  const payload = await requestJson(fetchImpl, exchangeUrl, {
    method: 'POST',
    headers: {
      Accept: 'application/json',
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      launch_token: String(launchToken || '').trim(),
    }),
  })
  const handoff = payload?.data || payload
  if (!handoff || typeof handoff !== 'object') {
    throw new Error('launch exchange response is invalid')
  }
  return handoff
}

export async function resolveExecutorHandoff({
  handoff,
  urlLike = globalThis.location,
  fetchImpl = globalThis.fetch,
  bootstrapInput,
} = {}) {
  if (handoff) {
    return handoff
  }
  const bootstrap = readExecutorBootstrapFromUrl(urlLike)
  if (bootstrap.handoff && String(bootstrap.handoff.token || '').trim()) {
    return bootstrap.handoff
  }
  if (bootstrap.launchToken) {
    return exchangeLaunchToken({
      launchToken: bootstrap.launchToken,
      exchangeUrl: bootstrap.exchangeUrl,
      fetchImpl,
    })
  }
  const manualBootstrap = readExecutorBootstrapFromInput(bootstrapInput, urlLike)
  if (manualBootstrap.handoff && String(manualBootstrap.handoff.token || '').trim()) {
    return manualBootstrap.handoff
  }
  if (manualBootstrap.launchToken) {
    return exchangeLaunchToken({
      launchToken: manualBootstrap.launchToken,
      exchangeUrl: manualBootstrap.exchangeUrl,
      fetchImpl,
    })
  }
  throw new Error('docs execution bootstrap is missing handoff or launch_token')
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

export function mountExecutorView(container, { handoff, dingdocs, fetchImpl = globalThis.fetch } = {}) {
  let resolvedHandoffPromise = null
  let manualBootstrapInput = ''

  async function getResolvedHandoff() {
    if (!resolvedHandoffPromise) {
      resolvedHandoffPromise = resolveExecutorHandoff({
        handoff,
        urlLike: globalThis.location,
        fetchImpl,
        bootstrapInput: manualBootstrapInput,
      })
    }
    return resolvedHandoffPromise
  }

  function resetResolvedHandoff() {
    resolvedHandoffPromise = null
  }

  async function runAction(startMessage, successMessage, action) {
    setStatus(container, startMessage)
    try {
      const payload = await action()
      setOutput(container, payload)
      setStatus(container, successMessage)
      return payload
    } catch (error) {
      setStatus(container, error instanceof Error ? error.message : String(error))
      throw error
    }
  }

  async function getDirectClient() {
    return createHandoffClient({
      handoff: await getResolvedHandoff(),
      fetchImpl,
    })
  }

  container.innerHTML = `
    <section class="executor-shell">
      <header>
        <h1>OpenClaw DingTalk Docs Executor</h1>
        <p data-role="status">Ready</p>
      </header>
      <div class="bootstrap">
        <label>
          Launch URL / Launch Token
          <textarea data-role="bootstrap-input" rows="3" placeholder="Paste launch_url or launch_token here"></textarea>
        </label>
        <button data-action="apply-bootstrap" type="button">Apply Launch Bootstrap</button>
      </div>
      <div class="actions">
        <button data-action="load-context" type="button">Load Context</button>
        <button data-action="prepare-execution" type="button">Prepare Execution</button>
        <button data-action="run-workbook-execution" type="button">Run Workbook Execution</button>
      </div>
      <pre data-role="output">{}</pre>
    </section>
  `

  container.querySelector('[data-action="apply-bootstrap"]')?.addEventListener('click', () => {
    manualBootstrapInput = String(container.querySelector('[data-role="bootstrap-input"]')?.value || '').trim()
    resetResolvedHandoff()
    setStatus(container, manualBootstrapInput ? 'Launch bootstrap updated' : 'Launch bootstrap cleared')
  })

  container.querySelector('[data-action="load-context"]')?.addEventListener('click', async () => {
    await runAction('Loading execution context...', 'Execution context loaded', async () => {
      const resolvedHandoff = await getResolvedHandoff()
      const directClient = await getDirectClient()
      return (
        (await callScriptRunner(dingdocs, 'openclaw.fetchExecutionContext', { handoff: resolvedHandoff })) ||
        (await directClient.fetchExecutionContext())
      )
    })
  })

  container.querySelector('[data-action="prepare-execution"]')?.addEventListener('click', async () => {
    await runAction('Preparing execution...', 'Executor prepared', async () => {
      const resolvedHandoff = await getResolvedHandoff()
      const directClient = await getDirectClient()
      return (
        (await callScriptRunner(dingdocs, 'openclaw.prepareExecution', { handoff: resolvedHandoff })) ||
        (await directClient.appendExecutionEvent({
          event_type: 'executor_ready',
          level: 'info',
          message: 'OpenClaw cool app executor is ready',
        }))
      )
    })
  })

  container.querySelector('[data-action="run-workbook-execution"]')?.addEventListener('click', async () => {
    await runAction('Running workbook execution...', 'Workbook execution finished', async () => {
      const resolvedHandoff = await getResolvedHandoff()
      return callScriptRunner(dingdocs, 'openclaw.runWorkbookExecution', {
        handoff: resolvedHandoff,
      })
    })
  })
}
