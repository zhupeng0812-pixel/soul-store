import { fork } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import {
  appendMessage,
  appendRunEvent,
  createArtifact,
  createRun,
  createSession,
  getModelProfile,
  getSecret,
  getSession,
  getWorkspace,
  updateMessage,
  updateRun,
  updateSession,
  upsertActionRecord,
} from './state.mjs'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

let runtimeProcess = null
let requestId = 0
const pendingCalls = new Map()
const assistantMessageIds = new Map()
const assistantBuffers = new Map()
let broadcastEvent = () => {}

function nextRequestId() {
  requestId += 1
  return `runtime-${requestId}`
}

function ensureRuntimeProcess() {
  if (runtimeProcess && runtimeProcess.connected) return runtimeProcess
  runtimeProcess = fork(path.join(__dirname, 'runtime/local-runtime.mjs'), {
    stdio: ['pipe', 'pipe', 'pipe', 'ipc'],
  })
  runtimeProcess.on('message', handleRuntimeMessage)
  runtimeProcess.on('exit', () => {
    runtimeProcess = null
  })
  return runtimeProcess
}

function handleRuntimeMessage(message) {
  if (message?.type === 'reply' && message.id) {
    const resolver = pendingCalls.get(message.id)
    if (!resolver) return
    pendingCalls.delete(message.id)
    if (message.ok) {
      resolver.resolve(message.result)
    } else {
      resolver.reject(new Error(message.error || 'Runtime call failed'))
    }
    return
  }

  if (message?.type === 'event' && message.event) {
    persistRuntimeEvent(message.event).catch((error) => {
      console.error('[desktop-runtime] persist event failed', error)
    })
    broadcastEvent(message.event)
  }
}

function callRuntime(method, params) {
  const child = ensureRuntimeProcess()
  return new Promise((resolve, reject) => {
    const id = nextRequestId()
    pendingCalls.set(id, { resolve, reject })
    child.send({ id, method, params })
  })
}

async function persistRuntimeEvent(event) {
  await appendRunEvent(event)

  switch (event.type) {
    case 'run.created':
      await updateRun(event.runId, { state: 'created' })
      break
    case 'run.mode_selected':
      break
    case 'run.planning_started':
      await updateRun(event.runId, { state: 'planning' })
      break
    case 'run.plan_ready':
      await updateRun(event.runId, {
        state: 'planning',
        latestSummary: String(event.payload.planSummary || ''),
      })
      break
    case 'message.delta': {
      const delta = String(event.payload.delta || '')
      const existingId = assistantMessageIds.get(event.runId)
      const nextContent = `${assistantBuffers.get(event.runId) || ''}${delta}`
      assistantBuffers.set(event.runId, nextContent)
      if (!existingId) {
        const message = await appendMessage({
          sessionId: event.sessionId,
          runId: event.runId,
          role: 'assistant',
          origin: 'local',
          content: nextContent,
          status: 'streaming',
        })
        assistantMessageIds.set(event.runId, message.messageId)
      } else {
        await updateMessage(existingId, {
          content: nextContent,
          status: 'streaming',
        })
      }
      await updateRun(event.runId, { state: 'running' })
      break
    }
    case 'message.completed': {
      const finalContent = String(event.payload.content || assistantBuffers.get(event.runId) || '')
      const existingId = assistantMessageIds.get(event.runId)
      assistantBuffers.set(event.runId, finalContent)
      if (!existingId) {
        const message = await appendMessage({
          sessionId: event.sessionId,
          runId: event.runId,
          role: 'assistant',
          origin: 'local',
          content: finalContent,
          status: 'completed',
        })
        assistantMessageIds.set(event.runId, message.messageId)
      } else {
        await updateMessage(existingId, {
          content: finalContent,
          status: 'completed',
        })
      }
      break
    }
    case 'tool.proposed':
      await upsertActionRecord({
        actionId: String(event.payload.toolCallId || ''),
        workspaceId: event.workspaceId,
        sessionId: event.sessionId,
        runId: event.runId,
        scope: 'local',
        actionType: String(event.payload.actionType || 'write_file'),
        summary: String(event.payload.summary || '待确认动作'),
        target: String(event.payload.target || ''),
        status: 'pending',
      })
      await updateRun(event.runId, { state: 'waiting_for_approval' })
      break
    case 'tool.approved':
      await upsertActionRecord({
        actionId: String(event.payload.toolCallId || ''),
        workspaceId: event.workspaceId,
        sessionId: event.sessionId,
        runId: event.runId,
        scope: 'local',
        actionType: 'write_file',
        summary: '用户已批准写入动作',
        target: String(event.payload.target || ''),
        status: 'approved',
      })
      break
    case 'tool.rejected':
      await upsertActionRecord({
        actionId: String(event.payload.toolCallId || ''),
        workspaceId: event.workspaceId,
        sessionId: event.sessionId,
        runId: event.runId,
        scope: 'local',
        actionType: 'write_file',
        summary: '用户已拒绝写入动作',
        target: '',
        status: 'rejected',
      })
      break
    case 'tool.started':
      await upsertActionRecord({
        actionId: String(event.payload.toolCallId || ''),
        workspaceId: event.workspaceId,
        sessionId: event.sessionId,
        runId: event.runId,
        scope: 'local',
        actionType: 'write_file',
        summary: '正在写入工作区文件',
        target: String(event.payload.target || ''),
        status: 'running',
      })
      await updateRun(event.runId, { state: 'running' })
      break
    case 'tool.completed':
      await upsertActionRecord({
        actionId: String(event.payload.toolCallId || ''),
        workspaceId: event.workspaceId,
        sessionId: event.sessionId,
        runId: event.runId,
        scope: 'local',
        actionType: 'write_file',
        summary: '文件写入完成',
        target: String(event.payload.target || ''),
        status: 'completed',
      })
      break
    case 'tool.failed':
      await upsertActionRecord({
        actionId: String(event.payload.toolCallId || ''),
        workspaceId: event.workspaceId,
        sessionId: event.sessionId,
        runId: event.runId,
        scope: 'local',
        actionType: 'write_file',
        summary: String(event.payload.error || '文件写入失败'),
        target: String(event.payload.target || ''),
        status: 'failed',
      })
      await updateRun(event.runId, { state: 'failed' })
      break
    case 'artifact.created':
      await createArtifact({
        artifactId: event.payload.artifactId,
        workspaceId: event.workspaceId,
        sessionId: event.sessionId,
        runId: event.runId,
        artifactType: event.payload.artifactType,
        storageKind: event.payload.storageKind,
        pathOrRef: event.payload.pathOrRef,
        title: event.payload.title,
      })
      break
    case 'run.completed':
      await updateRun(event.runId, { state: 'completed' })
      break
    case 'run.failed':
      await updateRun(event.runId, { state: 'failed' })
      break
    default:
      break
  }
}

export function setRuntimeEventBroadcaster(fn) {
  broadcastEvent = fn
}

export async function startDesktopRun(payload) {
  const workspace = await getWorkspace(payload.workspaceId)
  if (!workspace?.localRootPath) {
    throw new Error('本地 Runtime 仅支持本地工作区')
  }
  const modelProfile = await getModelProfile(payload.modelProfileId)
  if (!modelProfile) {
    throw new Error('模型配置不存在')
  }
  const apiKey = modelProfile.apiKeyRef ? await getSecret(modelProfile.apiKeyRef) : null

  let session = payload.sessionId ? await getSession(payload.sessionId) : null
  if (!session) {
    session = await createSession({
      workspaceId: payload.workspaceId,
      title: payload.message.slice(0, 20) || '新会话',
      mode: payload.mode,
      modelProfileId: payload.modelProfileId,
      contextRefs: payload.contextRefs,
    })
  } else {
    session = await updateSession(session.sessionId, {
      mode: payload.mode,
      modelProfileId: payload.modelProfileId,
      contextRefs: payload.contextRefs,
      title: session.title || payload.message.slice(0, 20) || '新会话',
    })
  }

  await appendMessage({
    sessionId: session.sessionId,
    role: 'user',
    origin: 'local',
    content: payload.message,
    status: 'completed',
    attachments: payload.contextRefs.map((refPath) => ({
      type: 'file',
      name: path.basename(refPath),
      path: refPath,
      size: 0,
    })),
  })

  const run = await createRun({
    sessionId: session.sessionId,
    workspaceId: payload.workspaceId,
    origin: 'local',
    mode: payload.mode,
    state: 'created',
  })

  await callRuntime('runtime.startRun', {
    runId: run.runId,
    sessionId: session.sessionId,
    workspaceId: payload.workspaceId,
    workspaceName: workspace.name,
    workspaceRoot: workspace.localRootPath,
    outputRoot: workspace.outputRoot || 'outputs',
    message: payload.message,
    contextRefs: payload.contextRefs,
    modelProfile,
    apiKey,
    mode: payload.mode,
  })

  return { session, run }
}

export async function cancelDesktopRun(runId) {
  await callRuntime('runtime.cancelRun', { runId })
  await updateRun(runId, { state: 'cancelled' })
  return { ok: true }
}

export async function respondDesktopTool(payload) {
  return callRuntime('runtime.respondTool', payload)
}

export async function testDesktopModel(profileId) {
  const modelProfile = await getModelProfile(profileId)
  if (!modelProfile) {
    throw new Error('模型配置不存在')
  }
  const apiKey = modelProfile.apiKeyRef ? await getSecret(modelProfile.apiKeyRef) : null
  return callRuntime('runtime.testModel', {
    modelProfile,
    apiKey,
  })
}
