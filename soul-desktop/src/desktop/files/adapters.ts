import { desktopApi } from '../api/desktop'
import type {
  DesktopFileContent,
  DesktopFileEntry,
  DesktopRemoteFileWriteResult,
  DesktopWorkspace,
} from '../types'

export interface DesktopFileAdapter {
  id: string
  scope: 'local' | 'remote'
  list(relativePath?: string): Promise<DesktopFileEntry[]>
  read(relativePath: string): Promise<DesktopFileContent>
  write(relativePath: string, content: string): Promise<DesktopRemoteFileWriteResult>
  mkdir(relativePath: string): Promise<{ ok: true }>
  rename(fromRelativePath: string, toRelativePath: string): Promise<{ ok: true }>
  delete(relativePath: string): Promise<{ ok: true }>
  openExternal(relativePath: string, file: DesktopFileContent): Promise<void>
  reveal(relativePath: string, file: DesktopFileContent): Promise<void>
}

async function openLocalFile(file: DesktopFileContent) {
  if (!file.absolutePath) {
    throw new Error('当前文件没有可打开的本地路径')
  }
  await desktopApi.app.openPath(file.absolutePath)
}

async function revealLocalFile(file: DesktopFileContent) {
  if (!file.absolutePath) {
    throw new Error('当前文件没有可定位的本地路径')
  }
  await desktopApi.app.revealPath(file.absolutePath)
}

async function openRemoteFile(instanceId: string, relativePath: string) {
  const targetDir = await desktopApi.app.selectDirectory()
  if (!targetDir) {
    return
  }
  const result = await desktopApi.cloud.downloadFile(instanceId, relativePath, targetDir)
  await desktopApi.app.openPath(result.savedTo)
}

async function revealRemoteFile(instanceId: string, relativePath: string) {
  const targetDir = await desktopApi.app.selectDirectory()
  if (!targetDir) {
    return
  }
  const result = await desktopApi.cloud.downloadFile(instanceId, relativePath, targetDir)
  await desktopApi.app.revealPath(result.savedTo)
}

export function createWorkspaceFileAdapter(workspace: DesktopWorkspace): DesktopFileAdapter {
  if (workspace.workspaceType === 'remote_shell' && workspace.remoteInstanceId) {
    return {
      id: `remote:${workspace.remoteInstanceId}`,
      scope: 'remote',
      list: (relativePath = '') => desktopApi.cloud.listFiles(workspace.remoteInstanceId!, relativePath),
      read: (relativePath: string) => desktopApi.cloud.readFile(workspace.remoteInstanceId!, relativePath),
      write: (relativePath: string, content: string) => desktopApi.cloud.writeFile(workspace.remoteInstanceId!, relativePath, content),
      mkdir: (relativePath: string) => desktopApi.cloud.mkdir(workspace.remoteInstanceId!, relativePath),
      rename: (fromRelativePath: string, toRelativePath: string) =>
        desktopApi.cloud.renameFile(workspace.remoteInstanceId!, fromRelativePath, toRelativePath),
      delete: (relativePath: string) => desktopApi.cloud.deleteFile(workspace.remoteInstanceId!, relativePath),
      openExternal: (relativePath: string) => openRemoteFile(workspace.remoteInstanceId!, relativePath),
      reveal: (relativePath: string) => revealRemoteFile(workspace.remoteInstanceId!, relativePath),
    }
  }

  return {
    id: `local:${workspace.workspaceId}`,
    scope: 'local',
    list: (relativePath = '') => desktopApi.files.list(workspace.workspaceId, relativePath),
    read: (relativePath: string) => desktopApi.files.read(workspace.workspaceId, relativePath),
    write: (relativePath: string, content: string) => desktopApi.files.write(workspace.workspaceId, relativePath, content),
    mkdir: (relativePath: string) => desktopApi.files.mkdir(workspace.workspaceId, relativePath),
    rename: (fromRelativePath: string, toRelativePath: string) =>
      desktopApi.files.rename(workspace.workspaceId, fromRelativePath, toRelativePath),
    delete: (relativePath: string) => desktopApi.files.delete(workspace.workspaceId, relativePath),
    openExternal: (_relativePath: string, file: DesktopFileContent) => openLocalFile(file),
    reveal: (_relativePath: string, file: DesktopFileContent) => revealLocalFile(file),
  }
}
