import { randomUUID } from 'node:crypto'
import fs from 'node:fs/promises'
import path from 'node:path'

const runControllers = new Map()
const pendingTools = new Map()

function nowIso() {
  return new Date().toISOString()
}

function send(message) {
  if (process.send) {
    process.send(message)
  }
}

function sendEvent(event) {
  send({ type: 'event', event })
}

function reply(id, ok, payload) {
  send({
    type: 'reply',
    id,
    ok,
    ...(ok ? { result: payload } : { error: payload }),
  })
}

function splitText(text, chunkSize = 36) {
  const source = text || ''
  const chunks = []
  for (let index = 0; index < source.length; index += chunkSize) {
    chunks.push(source.slice(index, index + chunkSize))
  }
  return chunks.length ? chunks : ['']
}

function sanitizeRelativePath(targetPath) {
  return String(targetPath || '')
    .replace(/\\/g, '/')
    .replace(/^\/+/, '')
}

function resolveWorkspacePath(workspaceRoot, relativePath = '') {
  const root = path.resolve(workspaceRoot)
  const target = path.resolve(root, sanitizeRelativePath(relativePath) || '.')
  if (!(target === root || target.startsWith(`${root}${path.sep}`))) {
    throw new Error('Path escapes workspace root')
  }
  return target
}

async function fileExists(filePath) {
  try {
    await fs.access(filePath)
    return true
  } catch {
    return false
  }
}

function normalizeBaseUrl(profile) {
  const raw = String(profile.baseUrl || '').trim().replace(/\/$/, '')
  if (!raw) throw new Error('模型配置缺少 baseUrl')
  return raw
}

async function callOpenAICompatible(profile, apiKey, messages, signal) {
  const base = normalizeBaseUrl(profile)
  const url = base.endsWith('/v1')
    ? `${base}/chat/completions`
    : `${base}/v1/chat/completions`
  const response = await fetch(url, {
    method: 'POST',
    signal,
    headers: {
      'Content-Type': 'application/json',
      ...(apiKey ? { Authorization: `Bearer ${apiKey}` } : {}),
    },
    body: JSON.stringify({
      model: profile.modelName,
      temperature: profile.temperature ?? 0.2,
      messages,
      stream: false,
    }),
  })
  if (!response.ok) {
    throw new Error(`模型请求失败: HTTP ${response.status}`)
  }
  const data = await response.json()
  return data?.choices?.[0]?.message?.content || ''
}

async function callOllama(profile, _apiKey, messages, signal) {
  const base = normalizeBaseUrl(profile)
  const response = await fetch(`${base}/api/chat`, {
    method: 'POST',
    signal,
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model: profile.modelName,
      stream: false,
      options: {
        temperature: profile.temperature ?? 0.2,
      },
      messages,
    }),
  })
  if (!response.ok) {
    throw new Error(`模型请求失败: HTTP ${response.status}`)
  }
  const data = await response.json()
  return data?.message?.content || ''
}

async function callModel(profile, apiKey, messages, signal) {
  if (profile.providerType === 'ollama') {
    return callOllama(profile, apiKey, messages, signal)
  }
  return callOpenAICompatible(profile, apiKey, messages, signal)
}

function extractJsonCandidate(raw) {
  const trimmed = String(raw || '').trim()
  if (!trimmed) return ''
  if (trimmed.startsWith('{') && trimmed.endsWith('}')) return trimmed
  const fenceMatch = trimmed.match(/```(?:json)?\s*([\s\S]+?)```/i)
  if (fenceMatch?.[1]) return fenceMatch[1].trim()
  const start = trimmed.indexOf('{')
  const end = trimmed.lastIndexOf('}')
  return start >= 0 && end > start ? trimmed.slice(start, end + 1) : ''
}

function safeParseJson(raw) {
  try {
    const candidate = extractJsonCandidate(raw)
    return candidate ? JSON.parse(candidate) : null
  } catch {
    return null
  }
}

function shouldSuggestWrite(message) {
  return /写|生成|整理|起草|草拟|导出|更新|修改|create|draft|rewrite|summar/i.test(message || '')
}

async function readContextFiles(workspaceRoot, contextRefs) {
  const refs = Array.isArray(contextRefs) ? contextRefs.slice(0, 6) : []
  const blocks = []
  for (const refPath of refs) {
    try {
      const target = resolveWorkspacePath(workspaceRoot, refPath)
      const stat = await fs.stat(target)
      if (!stat.isFile() || stat.size > 160_000) continue
      const content = await fs.readFile(target, 'utf-8')
      blocks.push(`文件: ${sanitizeRelativePath(refPath)}\n---\n${content.slice(0, 8000)}`)
    } catch {
      // ignore invalid refs
    }
  }
  return blocks
}

function buildAskMessages({ workspaceName, message, contextBlocks }) {
  return [
    {
      role: 'system',
      content:
        '你是 Soul Desktop 的本地共创智能体。输出要清晰、务实、适合非技术用户阅读。若引用上下文文件，要明确指出依据。',
    },
    {
      role: 'user',
      content: [
        `工作区: ${workspaceName}`,
        contextBlocks.length ? `上下文文件:\n${contextBlocks.join('\n\n')}` : '',
        `用户任务:\n${message}`,
      ].filter(Boolean).join('\n\n'),
    },
  ]
}

function buildPlanMessages({ workspaceName, message, contextBlocks }) {
  return [
    {
      role: 'system',
      content:
        '你是 Soul Desktop 的任务规划助手。请输出清晰的分步计划，包含目标、步骤、风险和建议产物，不要执行文件修改。',
    },
    {
      role: 'user',
      content: [
        `工作区: ${workspaceName}`,
        contextBlocks.length ? `上下文文件:\n${contextBlocks.join('\n\n')}` : '',
        `请为下面的目标生成计划:\n${message}`,
      ].filter(Boolean).join('\n\n'),
    },
  ]
}

function buildAgentMessages({ workspaceName, message, contextBlocks, outputRoot, contextRefs }) {
  return [
    {
      role: 'system',
      content: [
        '你是 Soul Desktop 的本地智能体。',
        '你必须返回 JSON，不要输出额外说明。',
        'JSON 结构:',
        '{',
        '  "assistant_reply": "给用户看的简洁说明",',
        '  "plan_summary": "3-6 行的计划摘要",',
        '  "proposed_actions": [',
        '    {',
        '      "type": "write_file",',
        '      "path": "相对工作区路径，优先写入 outputs/ 或用户指定文件",',
        '      "reason": "为什么要写这个文件",',
        '      "content": "完整文件内容",',
        '      "overwrite": false',
        '    }',
        '  ]',
        '}',
        '如果不需要写文件，proposed_actions 返回空数组。',
        `默认输出目录: ${outputRoot || 'outputs'}`,
        contextRefs?.length
          ? `若要修改已有文件，优先使用这些上下文文件之一: ${contextRefs.join(', ')}`
          : '若无明确目标文件，请把产物写到 outputs/ 下的新文件。',
      ].join('\n'),
    },
    {
      role: 'user',
      content: [
        `工作区: ${workspaceName}`,
        contextBlocks.length ? `上下文文件:\n${contextBlocks.join('\n\n')}` : '',
        `用户任务:\n${message}`,
      ].filter(Boolean).join('\n\n'),
    },
  ]
}

function createDefaultProposal({ message, assistantReply, contextRefs, outputRoot }) {
  const primaryRef = Array.isArray(contextRefs) && contextRefs[0] ? sanitizeRelativePath(contextRefs[0]) : ''
  const timestamp = new Date().toISOString().replace(/[:.]/g, '-')
  const targetPath = primaryRef || `${outputRoot || 'outputs'}/${timestamp}-result.md`
  return {
    type: 'write_file',
    path: targetPath,
    reason: shouldSuggestWrite(message) ? '根据当前任务生成结果文件，待用户确认后写入工作区。' : '整理本次产出为可交接文件。',
    content: assistantReply || '# 结果\n\n暂无内容\n',
    overwrite: Boolean(primaryRef),
  }
}

async function emitAssistantText(runContext, finalText) {
  let buffer = ''
  for (const chunk of splitText(finalText)) {
    buffer += chunk
    sendEvent({
      eventId: randomUUID(),
      runId: runContext.runId,
      sessionId: runContext.sessionId,
      workspaceId: runContext.workspaceId,
      origin: 'local',
      type: 'message.delta',
      payload: {
        delta: chunk,
        role: 'assistant',
      },
      createdAt: nowIso(),
    })
    await new Promise((resolve) => setTimeout(resolve, 12))
  }
  sendEvent({
    eventId: randomUUID(),
    runId: runContext.runId,
    sessionId: runContext.sessionId,
    workspaceId: runContext.workspaceId,
    origin: 'local',
    type: 'message.completed',
    payload: {
      content: buffer,
      role: 'assistant',
    },
    createdAt: nowIso(),
  })
}

async function handleStartRun(params) {
  const controller = new AbortController()
  runControllers.set(params.runId, controller)

  const runContext = {
    runId: params.runId,
    sessionId: params.sessionId,
    workspaceId: params.workspaceId,
  }

  const execute = async () => {
    sendEvent({
      eventId: randomUUID(),
      runId: params.runId,
      sessionId: params.sessionId,
      workspaceId: params.workspaceId,
      origin: 'local',
      type: 'run.created',
      payload: { mode: params.mode },
      createdAt: nowIso(),
    })
    sendEvent({
      eventId: randomUUID(),
      runId: params.runId,
      sessionId: params.sessionId,
      workspaceId: params.workspaceId,
      origin: 'local',
      type: 'run.mode_selected',
      payload: { mode: params.mode, modelProfileId: params.modelProfile.profileId },
      createdAt: nowIso(),
    })

    if (params.mode !== 'ask') {
      sendEvent({
        eventId: randomUUID(),
        runId: params.runId,
        sessionId: params.sessionId,
        workspaceId: params.workspaceId,
        origin: 'local',
        type: 'run.planning_started',
        payload: {},
        createdAt: nowIso(),
      })
    }

    const contextBlocks = await readContextFiles(params.workspaceRoot, params.contextRefs)
    let modelOutput = ''

    if (params.mode === 'ask') {
      modelOutput = await callModel(
        params.modelProfile,
        params.apiKey,
        buildAskMessages({
          workspaceName: params.workspaceName,
          message: params.message,
          contextBlocks,
        }),
        controller.signal,
      )
      await emitAssistantText(runContext, modelOutput)
      sendEvent({
        eventId: randomUUID(),
        runId: params.runId,
        sessionId: params.sessionId,
        workspaceId: params.workspaceId,
        origin: 'local',
        type: 'run.completed',
        payload: {},
        createdAt: nowIso(),
      })
      return
    }

    if (params.mode === 'plan') {
      modelOutput = await callModel(
        params.modelProfile,
        params.apiKey,
        buildPlanMessages({
          workspaceName: params.workspaceName,
          message: params.message,
          contextBlocks,
        }),
        controller.signal,
      )
      sendEvent({
        eventId: randomUUID(),
        runId: params.runId,
        sessionId: params.sessionId,
        workspaceId: params.workspaceId,
        origin: 'local',
        type: 'run.plan_ready',
        payload: { planSummary: modelOutput },
        createdAt: nowIso(),
      })
      await emitAssistantText(runContext, modelOutput)
      sendEvent({
        eventId: randomUUID(),
        runId: params.runId,
        sessionId: params.sessionId,
        workspaceId: params.workspaceId,
        origin: 'local',
        type: 'run.completed',
        payload: {},
        createdAt: nowIso(),
      })
      return
    }

    const raw = await callModel(
      params.modelProfile,
      params.apiKey,
      buildAgentMessages({
        workspaceName: params.workspaceName,
        message: params.message,
        contextBlocks,
        outputRoot: params.outputRoot,
        contextRefs: params.contextRefs,
      }),
      controller.signal,
    )
    const parsed = safeParseJson(raw) || {}
    const assistantReply = String(parsed.assistant_reply || parsed.reply || raw || '')
    const planSummary = String(parsed.plan_summary || '')
    const proposedActions = Array.isArray(parsed.proposed_actions) ? parsed.proposed_actions : []
    const proposal =
      proposedActions.find((item) => item?.type === 'write_file') ||
      (shouldSuggestWrite(params.message)
        ? createDefaultProposal({
            message: params.message,
            assistantReply,
            contextRefs: params.contextRefs,
            outputRoot: params.outputRoot,
          })
        : null)

    if (planSummary) {
      sendEvent({
        eventId: randomUUID(),
        runId: params.runId,
        sessionId: params.sessionId,
        workspaceId: params.workspaceId,
        origin: 'local',
        type: 'run.plan_ready',
        payload: { planSummary },
        createdAt: nowIso(),
      })
    }

    await emitAssistantText(runContext, assistantReply)

    if (!proposal) {
      sendEvent({
        eventId: randomUUID(),
        runId: params.runId,
        sessionId: params.sessionId,
        workspaceId: params.workspaceId,
        origin: 'local',
        type: 'run.completed',
        payload: {},
        createdAt: nowIso(),
      })
      return
    }

    const toolCallId = randomUUID()
    const targetRelativePath = sanitizeRelativePath(proposal.path || `${params.outputRoot}/result.md`)
    const absoluteTargetPath = resolveWorkspacePath(params.workspaceRoot, targetRelativePath)
    const overwrite = Boolean(proposal.overwrite) || (await fileExists(absoluteTargetPath))

    pendingTools.set(params.runId, {
      toolCallId,
      workspaceRoot: params.workspaceRoot,
      workspaceId: params.workspaceId,
      sessionId: params.sessionId,
      runId: params.runId,
      targetRelativePath,
      absoluteTargetPath,
      content: String(proposal.content || assistantReply),
      overwrite,
      summary: String(proposal.reason || '准备写入工作区文件'),
    })

    sendEvent({
      eventId: randomUUID(),
      runId: params.runId,
      sessionId: params.sessionId,
      workspaceId: params.workspaceId,
      origin: 'local',
      type: 'tool.proposed',
      payload: {
        toolCallId,
        actionType: 'write_file',
        summary: String(proposal.reason || '准备写入工作区文件'),
        target: targetRelativePath,
        overwrite,
        contentPreview: String(proposal.content || assistantReply).slice(0, 800),
      },
      createdAt: nowIso(),
    })
  }

  execute().catch((error) => {
    sendEvent({
      eventId: randomUUID(),
      runId: params.runId,
      sessionId: params.sessionId,
      workspaceId: params.workspaceId,
      origin: 'local',
      type: 'run.failed',
      payload: {
        error: error instanceof Error ? error.message : '运行失败',
      },
      createdAt: nowIso(),
    })
  }).finally(() => {
    runControllers.delete(params.runId)
  })

  return { ok: true }
}

async function handleToolRespond(params) {
  const proposal = pendingTools.get(params.runId)
  if (!proposal || proposal.toolCallId !== params.toolCallId) {
    throw new Error('未找到待处理的工具提议')
  }

  if (params.decision === 'reject') {
    sendEvent({
      eventId: randomUUID(),
      runId: proposal.runId,
      sessionId: proposal.sessionId,
      workspaceId: proposal.workspaceId,
      origin: 'local',
      type: 'tool.rejected',
      payload: {
        toolCallId: proposal.toolCallId,
      },
      createdAt: nowIso(),
    })
    sendEvent({
      eventId: randomUUID(),
      runId: proposal.runId,
      sessionId: proposal.sessionId,
      workspaceId: proposal.workspaceId,
      origin: 'local',
      type: 'run.completed',
      payload: {
        skipped: true,
      },
      createdAt: nowIso(),
    })
    pendingTools.delete(params.runId)
    return { ok: true }
  }

  const targetRelativePath = sanitizeRelativePath(
    params.targetRelativePath || proposal.targetRelativePath,
  )
  const absoluteTargetPath = resolveWorkspacePath(proposal.workspaceRoot, targetRelativePath)

  sendEvent({
    eventId: randomUUID(),
    runId: proposal.runId,
    sessionId: proposal.sessionId,
    workspaceId: proposal.workspaceId,
    origin: 'local',
    type: 'tool.approved',
    payload: {
      toolCallId: proposal.toolCallId,
      target: targetRelativePath,
    },
    createdAt: nowIso(),
  })
  sendEvent({
    eventId: randomUUID(),
    runId: proposal.runId,
    sessionId: proposal.sessionId,
    workspaceId: proposal.workspaceId,
    origin: 'local',
    type: 'tool.started',
    payload: {
      toolCallId: proposal.toolCallId,
      target: targetRelativePath,
    },
    createdAt: nowIso(),
  })

  await fs.mkdir(path.dirname(absoluteTargetPath), { recursive: true })
  await fs.writeFile(absoluteTargetPath, proposal.content, 'utf-8')

  const artifactId = randomUUID()
  sendEvent({
    eventId: randomUUID(),
    runId: proposal.runId,
    sessionId: proposal.sessionId,
    workspaceId: proposal.workspaceId,
    origin: 'local',
    type: 'artifact.created',
    payload: {
      artifactId,
      artifactType: 'file',
      storageKind: 'local',
      pathOrRef: targetRelativePath,
      title: path.basename(targetRelativePath),
    },
    createdAt: nowIso(),
  })
  sendEvent({
    eventId: randomUUID(),
    runId: proposal.runId,
    sessionId: proposal.sessionId,
    workspaceId: proposal.workspaceId,
    origin: 'local',
    type: 'tool.completed',
    payload: {
      toolCallId: proposal.toolCallId,
      target: targetRelativePath,
      artifactId,
    },
    createdAt: nowIso(),
  })
  sendEvent({
    eventId: randomUUID(),
    runId: proposal.runId,
    sessionId: proposal.sessionId,
    workspaceId: proposal.workspaceId,
    origin: 'local',
    type: 'run.completed',
    payload: {
      artifactRefs: [targetRelativePath],
    },
    createdAt: nowIso(),
  })
  pendingTools.delete(params.runId)
  return { ok: true }
}

async function handleCancelRun(params) {
  const controller = runControllers.get(params.runId)
  if (controller) {
    controller.abort()
    runControllers.delete(params.runId)
  }
  pendingTools.delete(params.runId)
  return { ok: true }
}

async function handleTestModel(params) {
  try {
    const content = await callModel(
      params.modelProfile,
      params.apiKey,
      [
        {
          role: 'user',
          content: '请只回复 OK',
        },
      ],
      new AbortController().signal,
    )
    return {
      ok: true,
      providerType: params.modelProfile.providerType,
      detail: content || '模型请求成功',
    }
  } catch (error) {
    return {
      ok: false,
      providerType: params.modelProfile.providerType,
      detail: error instanceof Error ? error.message : '模型请求失败',
    }
  }
}

process.on('message', async (message) => {
  if (!message?.id || !message?.method) return

  try {
    switch (message.method) {
      case 'runtime.startRun':
        reply(message.id, true, await handleStartRun(message.params))
        break
      case 'runtime.respondTool':
        reply(message.id, true, await handleToolRespond(message.params))
        break
      case 'runtime.cancelRun':
        reply(message.id, true, await handleCancelRun(message.params))
        break
      case 'runtime.testModel':
        reply(message.id, true, await handleTestModel(message.params))
        break
      default:
        throw new Error(`Unknown runtime method: ${message.method}`)
    }
  } catch (error) {
    reply(message.id, false, error instanceof Error ? error.message : 'Runtime error')
  }
})
