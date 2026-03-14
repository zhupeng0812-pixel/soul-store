import fs from 'node:fs/promises'
import { app } from 'electron'

const USER_DATA_DIR = 'C:/Users/zhuyu/AppData/Roaming/soul-desktop'
const REPORT_PATH = 'D:/code/soul-store/soul-desktop/.codex-temp-measure-report.json'
const LOG_PATH = 'D:/code/soul-store/soul-desktop/.codex-temp-measure-run.log'
app.setPath('userData', USER_DATA_DIR)

async function log(message, payload = null) {
  const line = `${new Date().toISOString()} ${message}${payload ? ` ${JSON.stringify(payload)}` : ''}\n`
  await fs.appendFile(LOG_PATH, line, 'utf8')
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function nowMs() {
  return Date.now()
}

function chooseCurrentWorkspace(state) {
  const remoteWorkspaces = (state.workspaces || []).filter((item) => item.workspaceType === 'remote_shell' && item.remoteInstanceId)
  if (!remoteWorkspaces.length) {
    throw new Error('No remote workspace found in desktop state')
  }
  return remoteWorkspaces.sort((a, b) => String(b.lastOpenedAt || '').localeCompare(String(a.lastOpenedAt || '')))[0]
}

await fs.writeFile(LOG_PATH, '', 'utf8')
await log('script.start')
await app.whenReady()
await log('app.ready')

const { readState } = await import('./electron/state.mjs')
const {
  getCloudSession,
  setCloudEventBroadcaster,
  startRemoteChatStream,
  stopRemoteChatStream,
  sendRemoteChatMessage,
  listRemoteChatMessages,
} = await import('./electron/cloud-manager.mjs')

const cloudSession = await getCloudSession()
await log('cloud.session', { loggedIn: cloudSession.loggedIn, email: cloudSession.user?.email || null })
if (!cloudSession.loggedIn) {
  throw new Error('Cloud session is not logged in')
}

const state = await readState()
const workspace = chooseCurrentWorkspace(state)
const workspaceState = (state.workspaceStates || []).find((item) => item.workspaceId === workspace.workspaceId) || null
const instanceId = workspace.remoteInstanceId
const model = workspaceState?.preferredRemoteModel || null
const sessionKey = `latency-verify-${Math.floor(Date.now() / 1000)}`
const channelId = `latency-channel-${Math.random().toString(36).slice(2, 10)}`

await log('workspace.selected', {
  workspaceId: workspace.workspaceId,
  workspaceName: workspace.name,
  instanceId,
  model,
  sessionKey,
  channelId,
})

let activeTrial = null
let activeResolver = null

setCloudEventBroadcaster((event) => {
  if (event.channelId !== channelId) return
  void log('stream.event', {
    type: event.type,
    sessionKey: event.sessionKey || null,
    hasDelta: Boolean(event.payload?.delta),
    hasContent: Boolean(event.payload?.content),
    message: event.payload?.message || null,
  })
  if (event.type === 'connected') {
    if (activeTrial && activeTrial.connectedAt == null) {
      activeTrial.connectedAt = nowMs()
    }
    return
  }
  if (!activeTrial || !activeResolver) return
  if (event.type === 'token' && activeTrial.firstTokenAt == null) {
    activeTrial.firstTokenAt = nowMs()
    return
  }
  if (event.type === 'message') {
    activeTrial.completedAt = nowMs()
    activeTrial.replyPreview = String(event.payload.content || event.payload.text || '').slice(0, 120)
    const resolve = activeResolver.resolve
    activeResolver = null
    resolve('message')
    return
  }
  if (event.type === 'error') {
    activeTrial.error = String(event.payload.message || 'stream_error')
    const reject = activeResolver.reject
    activeResolver = null
    reject(new Error(activeTrial.error))
  }
})

async function measureTrial(label, message, timeoutMs = 45000) {
  const beforeMessages = await listRemoteChatMessages(instanceId, sessionKey).catch(() => [])
  const trial = {
    label,
    prompt: message,
    requestedAt: nowMs(),
    sendAckAt: null,
    connectedAt: null,
    firstTokenAt: null,
    completedAt: null,
    replyPreview: '',
    error: null,
    timedOut: false,
    messageId: null,
    beforeMessageCount: beforeMessages.length,
  }
  activeTrial = trial
  await log('trial.start', { label, beforeMessageCount: beforeMessages.length })

  const completion = new Promise((resolve, reject) => {
    const timeout = setTimeout(() => {
      if (activeResolver) {
        activeResolver = null
      }
      trial.timedOut = true
      reject(new Error('timeout'))
    }, timeoutMs)
    activeResolver = {
      resolve: (value) => {
        clearTimeout(timeout)
        resolve(value)
      },
      reject: (error) => {
        clearTimeout(timeout)
        reject(error)
      },
    }
  })

  try {
    const sendResult = await sendRemoteChatMessage({
      instanceId,
      sessionKey,
      message,
      model,
    })
    trial.sendAckAt = nowMs()
    trial.messageId = sendResult.messageId
    await log('trial.sendAck', { label, messageId: trial.messageId, sendAckMs: trial.sendAckAt - trial.requestedAt })
    try {
      await completion
    } catch (error) {
      trial.error = trial.error || (error instanceof Error ? error.message : String(error))
      await log('trial.await.error', { label, error: trial.error })
    }
  } catch (error) {
    trial.error = error instanceof Error ? error.message : String(error)
    await log('trial.send.error', { label, error: trial.error })
  }

  await sleep(500)
  const afterMessages = await listRemoteChatMessages(instanceId, sessionKey).catch(() => [])
  const assistantAfterSend = afterMessages.slice(beforeMessages.length + 1).find((item) => item.role === 'assistant') || null
  activeTrial = null
  activeResolver = null

  const result = {
    label,
    messageId: trial.messageId,
    sendAckMs: trial.sendAckAt == null ? null : trial.sendAckAt - trial.requestedAt,
    streamConnectedMs: trial.connectedAt == null ? null : trial.connectedAt - trial.requestedAt,
    firstTokenMs: trial.firstTokenAt == null ? null : trial.firstTokenAt - trial.requestedAt,
    completedMs: trial.completedAt == null ? null : trial.completedAt - trial.requestedAt,
    timedOut: trial.timedOut,
    error: trial.error,
    beforeMessageCount: beforeMessages.length,
    afterMessageCount: afterMessages.length,
    syncedAssistantReply: assistantAfterSend ? String(assistantAfterSend.content || '').slice(0, 120) : '',
    streamReplyPreview: trial.replyPreview,
  }
  await log('trial.result', result)
  return result
}

const report = {
  ok: true,
  workspaceId: workspace.workspaceId,
  workspaceName: workspace.name,
  instanceId,
  preferredModel: model,
  sessionKey,
  results: [],
}

try {
  await startRemoteChatStream(instanceId, sessionKey, channelId)
  await log('stream.started')
  await sleep(500)
  report.results.push(await measureTrial('slash_help', '/help'))
  await sleep(1000)
  report.results.push(await measureTrial('model_ok', 'Reply with OK only.'))
} catch (error) {
  report.ok = false
  report.error = error instanceof Error ? error.message : String(error)
  await log('script.error', { error: report.error })
} finally {
  await stopRemoteChatStream(channelId).catch(() => {})
  await log('stream.stopped')
  await fs.writeFile(REPORT_PATH, JSON.stringify(report, null, 2), 'utf8')
  await log('report.written', { reportPath: REPORT_PATH })
  await sleep(200)
  app.quit()
}
