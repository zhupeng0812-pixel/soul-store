import { dialog } from 'electron'
import fs from 'node:fs/promises'
import path from 'node:path'
import { getArtifact, getWorkspace, listSessionArtifacts, listSessionMessages } from './state.mjs'

function sanitizeName(value) {
  return String(value || 'handoff')
    .replace(/[\\/:*?"<>|]+/g, '-')
    .replace(/\s+/g, '-')
    .slice(0, 80)
}

export async function exportDesktopHandoff(payload, browserWindow) {
  const selected = await dialog.showOpenDialog(browserWindow, {
    properties: ['openDirectory', 'createDirectory'],
    title: '选择交接包导出目录',
  })
  if (selected.canceled || !selected.filePaths[0]) {
    throw new Error('已取消导出')
  }

  const workspace = await getWorkspace(payload.workspaceId)
  if (!workspace) throw new Error('工作区不存在')

  const outputRoot = path.join(
    selected.filePaths[0],
    `${sanitizeName(payload.title)}-${new Date().toISOString().slice(0, 10)}`,
  )
  const artifactRoot = path.join(outputRoot, 'artifacts')
  await fs.mkdir(artifactRoot, { recursive: true })

  const messages = (await listSessionMessages(payload.sessionId)).filter((item) =>
    payload.messageIds?.length ? payload.messageIds.includes(item.messageId) : true,
  )
  const artifacts = (await listSessionArtifacts(payload.sessionId)).filter((item) =>
    payload.artifactIds?.length ? payload.artifactIds.includes(item.artifactId) : true,
  )

  const copiedArtifacts = []
  for (const artifact of artifacts) {
    const record = await getArtifact(artifact.artifactId)
    if (!record || record.storageKind !== 'local' || !workspace.localRootPath) continue
    const source = path.join(workspace.localRootPath, record.pathOrRef)
    const target = path.join(artifactRoot, path.basename(record.pathOrRef))
    try {
      await fs.copyFile(source, target)
      copiedArtifacts.push(path.relative(outputRoot, target))
    } catch {
      // ignore copy failure and keep ref only
    }
  }

  const summaryPath = path.join(outputRoot, 'handoff.md')
  const markdown = [
    `# ${payload.title}`,
    '',
    '## 任务摘要',
    payload.summary || '暂无摘要',
    '',
    '## 下一步建议',
    ...(payload.nextSteps?.length
      ? payload.nextSteps.map((item) => `- ${item}`)
      : ['- 暂无']),
    '',
    '## 关键消息节选',
    ...messages.map((item) => `### ${item.role}\n\n${item.content || ''}\n`),
    '',
    '## 结果产物',
    ...(artifacts.length
      ? artifacts.map((item) => `- ${item.title}: ${item.pathOrRef}`)
      : ['- 暂无']),
    '',
    copiedArtifacts.length ? '## 已复制文件\n' : '',
    ...copiedArtifacts.map((item) => `- ${item}`),
  ]
    .filter(Boolean)
    .join('\n')

  await fs.writeFile(summaryPath, markdown, 'utf-8')

  return {
    outputDir: outputRoot,
    summaryPath,
  }
}
