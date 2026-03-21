import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'

import {
  deleteWorkspacePathOnDisk,
  fileKindForPath,
  importLocalFileToWorkspace,
  listWorkspaceFilesOnDisk,
  mkdirWorkspacePathOnDisk,
  readWorkspaceFileFromDisk,
  renameWorkspacePathOnDisk,
  resolveWorkspacePath,
  writeWorkspaceFileToDisk,
} from '../electron/workspace-files.mjs'

async function createTempWorkspace() {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), 'soul-desktop-workspace-'))
  await fs.mkdir(path.join(root, 'materials'), { recursive: true })
  await fs.writeFile(path.join(root, 'materials', 'brief.md'), '# Brief\n', 'utf-8')
  return root
}

test('resolveWorkspacePath blocks path escape', () => {
  assert.throws(() => resolveWorkspacePath('/tmp/workspace', '../etc/passwd'), /Path escapes workspace root/)
})

test('fileKindForPath maps common Sprint A preview types', () => {
  assert.equal(fileKindForPath('brief.md'), 'markdown')
  assert.equal(fileKindForPath('data.json'), 'json')
  assert.equal(fileKindForPath('table.csv'), 'csv')
  assert.equal(fileKindForPath('app.js'), 'text')
  assert.equal(fileKindForPath('service.py'), 'text')
  assert.equal(fileKindForPath('report.pdf'), 'pdf')
  assert.equal(fileKindForPath('diagram.png'), 'image')
  assert.equal(fileKindForPath('voice.mp3'), 'audio')
  assert.equal(fileKindForPath('clip.mp4'), 'video')
  assert.equal(fileKindForPath('notes.txt'), 'text')
})

test('readWorkspaceFileFromDisk returns inline media preview for small audio/video files', async () => {
  const root = await createTempWorkspace()
  const audioBytes = Buffer.from('small-audio-preview')
  const videoBytes = Buffer.from('small-video-preview')

  await fs.writeFile(path.join(root, 'materials', 'voice.mp3'), audioBytes)
  await fs.writeFile(path.join(root, 'materials', 'clip.mp4'), videoBytes)

  const audio = await readWorkspaceFileFromDisk(root, 'materials/voice.mp3')
  const video = await readWorkspaceFileFromDisk(root, 'materials/clip.mp4')

  assert.equal(audio.kind, 'audio')
  assert.equal(audio.previewState, 'ready')
  assert.match(audio.dataUrl || '', /^data:audio\/mpeg;base64,/)

  assert.equal(video.kind, 'video')
  assert.equal(video.previewState, 'ready')
  assert.match(video.dataUrl || '', /^data:video\/mp4;base64,/)
})

test('readWorkspaceFileFromDisk degrades oversized video previews', async () => {
  const root = await createTempWorkspace()
  const oversizedPath = path.join(root, 'materials', 'large.mp4')
  await fs.writeFile(oversizedPath, '')
  await fs.truncate(oversizedPath, 81 * 1024 * 1024)

  const preview = await readWorkspaceFileFromDisk(root, 'materials/large.mp4')

  assert.equal(preview.kind, 'video')
  assert.equal(preview.previewState, 'too_large')
  assert.equal(preview.dataUrl, undefined)
  assert.match(preview.previewMessage || '', /80MB/)
})

test('workspace file helpers support list read write rename delete flow', async () => {
  const root = await createTempWorkspace()

  await writeWorkspaceFileToDisk(root, 'outputs/result.md', '# Result\n')
  await mkdirWorkspacePathOnDisk(root, 'notes')

  const rootEntries = await listWorkspaceFilesOnDisk(root)
  const rootNames = rootEntries.map((entry) => entry.name)
  assert.deepEqual(rootNames, ['materials', 'notes', 'outputs'])

  const file = await readWorkspaceFileFromDisk(root, 'outputs/result.md')
  assert.equal(file.kind, 'markdown')
  assert.equal(file.content, '# Result\n')

  await renameWorkspacePathOnDisk(root, 'outputs/result.md', 'outputs/final.md')
  const renamed = await readWorkspaceFileFromDisk(root, 'outputs/final.md')
  assert.equal(renamed.content, '# Result\n')

  const deleted = await deleteWorkspacePathOnDisk(root, 'outputs/final.md')
  assert.equal(deleted.ok, true)
  const trashEntries = await fs.readdir(path.join(root, '.trash'))
  assert.equal(trashEntries.length, 1)
})

test('workspace file helpers can import an external file into the workspace', async () => {
  const root = await createTempWorkspace()
  const sourceDir = await fs.mkdtemp(path.join(os.tmpdir(), 'soul-desktop-import-'))
  const sourcePath = path.join(sourceDir, 'pasted-image.png')
  await fs.writeFile(sourcePath, Buffer.from('png-binary-placeholder'))

  const result = await importLocalFileToWorkspace(root, sourcePath, 'materials/pasted-image.png')
  const imported = await fs.readFile(path.join(root, 'materials', 'pasted-image.png'))

  assert.equal(result.ok, true)
  assert.equal(result.relativePath, 'materials/pasted-image.png')
  assert.equal(imported.toString('utf8'), 'png-binary-placeholder')
})
