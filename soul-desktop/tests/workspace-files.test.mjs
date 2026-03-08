import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import os from 'node:os'
import path from 'node:path'

import {
  deleteWorkspacePathOnDisk,
  fileKindForPath,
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
  assert.equal(fileKindForPath('report.pdf'), 'pdf')
  assert.equal(fileKindForPath('diagram.png'), 'image')
  assert.equal(fileKindForPath('notes.txt'), 'text')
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
