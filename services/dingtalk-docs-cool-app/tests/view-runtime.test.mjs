import test from 'node:test'
import assert from 'node:assert/strict'

import {
  callScriptRunnerBestEffort,
  getExecutorRuntimeDiagnostics,
  resolveLaunchNavigationTarget,
  runWorkbookExecutionWithFallback,
  readExecutorBootstrapFromInput,
  readExecutorBootstrapFromUrl,
  resolveExecutorHandoff,
  runWorkbookExecutionViaScriptRunner,
} from '../src/lib/view-runtime.mjs'

function jsonResponse(payload) {
  return {
    async json() {
      return payload
    },
  }
}

test('readExecutorBootstrapFromUrl prefers launch_token when present', () => {
  const bootstrap = readExecutorBootstrapFromUrl(
    'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-001',
  )

  assert.deepEqual(bootstrap, {
    launchToken: 'launch-token-001',
    exchangeUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
    handoff: null,
  })
})

test('readExecutorBootstrapFromInput parses launch_url', () => {
  const bootstrap = readExecutorBootstrapFromInput(
    'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-002',
    'https://cool-app.example.com/view.html',
  )

  assert.deepEqual(bootstrap, {
    launchToken: 'launch-token-002',
    exchangeUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
    handoff: null,
  })
})

test('readExecutorBootstrapFromUrl supports browser Location-like objects', () => {
  const bootstrap = readExecutorBootstrapFromUrl({
    href: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-location',
    search: '?launch_token=launch-token-location',
  })

  assert.deepEqual(bootstrap, {
    launchToken: 'launch-token-location',
    exchangeUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
    handoff: null,
  })
})

test('readExecutorBootstrapFromInput treats bare value as launch_token', () => {
  const bootstrap = readExecutorBootstrapFromInput(
    'launch-token-003',
    'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html',
  )

  assert.deepEqual(bootstrap, {
    launchToken: 'launch-token-003',
    exchangeUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
    handoff: null,
  })
})

test('readExecutorBootstrapFromInput accepts launch_token query fragments', () => {
  const bootstrap = readExecutorBootstrapFromInput(
    'launch_token=launch-token-005',
    'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html',
  )

  assert.deepEqual(bootstrap, {
    launchToken: 'launch-token-005',
    exchangeUrl: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
    handoff: null,
  })
})

test('resolveLaunchNavigationTarget returns full url when input points at a different page version', () => {
  const target = resolveLaunchNavigationTarget(
    'https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/view.html?v=94bfb5fbdcfc&launch_token=test-token',
    'https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/view.html?v=0dcc62d12f8f',
  )

  assert.equal(
    target,
    'https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/view.html?v=94bfb5fbdcfc&launch_token=test-token',
  )
})

test('resolveLaunchNavigationTarget ignores launch urls that already match current page', () => {
  const target = resolveLaunchNavigationTarget(
    'https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/view.html?v=94bfb5fbdcfc',
    'https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/view.html?v=94bfb5fbdcfc',
  )

  assert.equal(target, null)
})

test('callScriptRunnerBestEffort returns null when script runner times out', async () => {
  const result = await callScriptRunnerBestEffort(
    {
      script: {
        async run() {
          return new Promise(() => {})
        },
      },
    },
    'openclaw.fetchExecutionContext',
    { handoff: { token: 'handoff-timeout-001' } },
    { timeoutMs: 1 },
  )

  assert.equal(result, null)
})

test('callScriptRunnerBestEffort returns null when script runner rejects', async () => {
  const result = await callScriptRunnerBestEffort(
    {
      script: {
        async run() {
          throw new Error('execute timeout')
        },
      },
    },
    'openclaw.fetchExecutionContext',
    { handoff: { token: 'handoff-timeout-002' } },
  )

  assert.equal(result, null)
})

test('resolveExecutorHandoff exchanges launch_token for handoff payload', async () => {
  const requests = []

  const handoff = await resolveExecutorHandoff({
    urlLike:
      'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?launch_token=launch-token-001',
    fetchImpl: async (url, options = {}) => {
      requests.push({ url, options })
      return jsonResponse({
        ok: true,
        data: {
          token: 'handoff-token-001',
          fetch_url: 'https://gateway.example.com/context',
          append_event_url: 'https://gateway.example.com/events',
          finish_url: 'https://gateway.example.com/finish',
        },
      })
    },
  })

  assert.deepEqual(handoff, {
    token: 'handoff-token-001',
    fetch_url: 'https://gateway.example.com/context',
    append_event_url: 'https://gateway.example.com/events',
    finish_url: 'https://gateway.example.com/finish',
  })
  assert.deepEqual(requests, [
    {
      url: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
      options: {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          launch_token: 'launch-token-001',
        }),
      },
    },
  ])
})

test('resolveExecutorHandoff keeps direct handoff compatibility', async () => {
  const handoff = await resolveExecutorHandoff({
    urlLike:
      'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html?token=handoff-token-001&fetch_url=https%3A%2F%2Fgateway.example.com%2Fcontext&append_event_url=https%3A%2F%2Fgateway.example.com%2Fevents&finish_url=https%3A%2F%2Fgateway.example.com%2Ffinish',
  })

  assert.deepEqual(handoff, {
    token: 'handoff-token-001',
    fetchUrl: 'https://gateway.example.com/context',
    appendEventUrl: 'https://gateway.example.com/events',
    finishUrl: 'https://gateway.example.com/finish',
  })
})

test('resolveExecutorHandoff exchanges manual launch_token when url bootstrap is missing', async () => {
  const requests = []

  const handoff = await resolveExecutorHandoff({
    urlLike: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/view.html',
    bootstrapInput: 'launch-token-004',
    fetchImpl: async (url, options = {}) => {
      requests.push({ url, options })
      return jsonResponse({
        ok: true,
        data: {
          token: 'handoff-token-004',
          fetch_url: 'https://gateway.example.com/context',
          append_event_url: 'https://gateway.example.com/events',
          finish_url: 'https://gateway.example.com/finish',
        },
      })
    },
  })

  assert.deepEqual(handoff, {
    token: 'handoff-token-004',
    fetch_url: 'https://gateway.example.com/context',
    append_event_url: 'https://gateway.example.com/events',
    finish_url: 'https://gateway.example.com/finish',
  })
  assert.deepEqual(requests, [
    {
      url: 'https://gateway.example.com/api/v1/dingtalk/docs/cool-app/launches/exchange',
      options: {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          launch_token: 'launch-token-004',
        }),
      },
    },
  ])
})

test('runWorkbookExecutionViaScriptRunner throws when DingTalk script runner is unavailable', async () => {
  await assert.rejects(
    runWorkbookExecutionViaScriptRunner({
      dingdocs: {},
      handoff: { token: 'handoff-token-001' },
      diagnostics: {
        window_name: 'plain-window',
        script_runner_available: false,
      },
    }),
    /plain-window/,
  )
})

test('runWorkbookExecutionViaScriptRunner returns script runner payload when available', async () => {
  const payload = await runWorkbookExecutionViaScriptRunner({
    dingdocs: {
      script: {
        async run(name, args) {
          assert.equal(name, 'openclaw.runWorkbookExecution')
          assert.deepEqual(args, {
            handoff: { token: 'handoff-token-002' },
          })
          return { ok: true, status: 'applied' }
        },
      },
    },
    handoff: { token: 'handoff-token-002' },
  })

  assert.deepEqual(payload, { ok: true, status: 'applied' })
})

test('getExecutorRuntimeDiagnostics reports runner and workbook availability', () => {
  const diagnostics = getExecutorRuntimeDiagnostics({
    dingdocs: {
      script: {
        run() {},
      },
      workbook: {
        getSheetByName() {},
      },
      alpha: true,
    },
    locationLike: {
      href: 'https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/view.html?v=debug',
    },
    windowName: 'workbook|app-001|sidebar|1|0.0.2',
    webkitHandlersPresent: true,
  })

  assert.deepEqual(diagnostics, {
    window_name: 'workbook|app-001|sidebar|1|0.0.2',
    location_href: 'https://soulstore.ciqtek.com/api/v1/dingtalk/docs/cool-app/view.html?v=debug',
    dingdocs_available: true,
    script_runner_available: true,
    workbook_available: true,
    webkit_message_handlers_present: true,
    dingdocs_keys: ['alpha', 'script', 'workbook'],
  })
})

test('runWorkbookExecutionWithFallback executes locally when script runner returns null', async () => {
  const requests = []
  const payload = await runWorkbookExecutionWithFallback({
    dingdocs: {
      script: {
        async run(name, args) {
          assert.equal(name, 'openclaw.runWorkbookExecution')
          assert.equal(args.handoff.token, 'handoff-token-local')
          assert.equal(args.handoff.fetch_url, 'https://gateway.example.com/context')
          assert.equal(args.handoff.append_event_url, 'https://gateway.example.com/events')
          assert.equal(args.handoff.finish_url, 'https://gateway.example.com/finish')
          return null
        },
      },
      workbook: {
        name: 'fake-workbook',
      },
    },
    handoff: {
      token: 'handoff-token-local',
      fetch_url: 'https://gateway.example.com/context',
      append_event_url: 'https://gateway.example.com/events',
      finish_url: 'https://gateway.example.com/finish',
    },
    fetchImpl: async (url, options = {}) => {
      requests.push({ url, options })
      if (url === 'https://gateway.example.com/context') {
        return jsonResponse({
          ok: true,
          data: {
            execution: {
              execution_id: 'docexec-local-001',
              requested_operations: [],
            },
          },
        })
      }
      if (url === 'https://gateway.example.com/finish') {
        return jsonResponse({ ok: true, data: { status: 'applied' } })
      }
      return jsonResponse({ ok: true, data: { sequence_no: 1 } })
    },
    runnerImpl: async ({ context, dingdocsScript, appendExecutionEvent, finishExecution }) => {
      assert.equal(context.data.execution.execution_id, 'docexec-local-001')
      assert.equal(dingdocsScript.workbook.name, 'fake-workbook')
      await appendExecutionEvent({
        event_type: 'operation_applied',
        message: 'local fallback wrote workbook',
      })
      await finishExecution({
        status: 'applied',
        result_summary: 'local fallback applied',
      })
      return { status: 'applied', mode: 'local_fallback' }
    },
  })

  assert.deepEqual(payload, { status: 'applied', mode: 'local_fallback' })
  assert.deepEqual(
    requests.map((item) => item.url),
    [
      'https://gateway.example.com/context',
      'https://gateway.example.com/events',
      'https://gateway.example.com/finish',
    ],
  )
})

test('runWorkbookExecutionWithFallback prefers current global Dingdocs over stale captured reference', async () => {
  const previousDingdocs = globalThis.Dingdocs
  const requests = []
  globalThis.Dingdocs = {
    script: {
      async run(name, args) {
        assert.equal(name, 'openclaw.runWorkbookExecution')
        assert.equal(args.handoff.token, 'handoff-token-global')
        return null
      },
    },
    workbook: {
      name: 'fresh-global-workbook',
    },
  }

  try {
    const payload = await runWorkbookExecutionWithFallback({
      dingdocs: {
        script: {
          async run() {
            assert.fail('stale captured Dingdocs runner should not be used')
          },
        },
      },
      handoff: {
        token: 'handoff-token-global',
        fetch_url: 'https://gateway.example.com/context',
        append_event_url: 'https://gateway.example.com/events',
        finish_url: 'https://gateway.example.com/finish',
      },
      fetchImpl: async (url) => {
        requests.push(url)
        if (url === 'https://gateway.example.com/context') {
          return jsonResponse({
            ok: true,
            data: {
              execution: {
                execution_id: 'docexec-global-001',
                requested_operations: [],
              },
            },
          })
        }
        if (url === 'https://gateway.example.com/finish') {
          return jsonResponse({ ok: true, data: { status: 'applied' } })
        }
        return jsonResponse({ ok: true, data: { sequence_no: 1 } })
      },
      runnerImpl: async ({ dingdocsScript, appendExecutionEvent, finishExecution }) => {
        assert.equal(dingdocsScript.workbook.name, 'fresh-global-workbook')
        await appendExecutionEvent({
          event_type: 'operation_applied',
          message: 'used fresh global Dingdocs runtime',
        })
        await finishExecution({
          status: 'applied',
          result_summary: 'global Dingdocs runtime applied',
        })
        return { status: 'applied', mode: 'fresh_global_runtime' }
      },
    })

    assert.deepEqual(payload, { status: 'applied', mode: 'fresh_global_runtime' })
    assert.deepEqual(requests, [
      'https://gateway.example.com/context',
      'https://gateway.example.com/events',
      'https://gateway.example.com/finish',
    ])
  } finally {
    globalThis.Dingdocs = previousDingdocs
  }
})

test('runWorkbookExecutionWithFallback throws when neither script runner result nor workbook is available', async () => {
  await assert.rejects(
    runWorkbookExecutionWithFallback({
      dingdocs: {
        script: {
          async run() {
            return null
          },
        },
      },
      handoff: { token: 'handoff-token-003' },
      diagnostics: {
        window_name: 'workbook|app-001|sidebar|1|0.0.2',
        script_runner_available: true,
        workbook_available: false,
      },
    }),
    /workbook api is unavailable/,
  )
})
