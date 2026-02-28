import { apiClient } from './client'

export interface FileListEntry {
  name: string
  path: string
  is_dir: boolean
  size?: number
  mtime?: string
}

export interface ShellFilesRoot {
  paths?: string[]
  entries?: FileListEntry[]
}

export async function listShellFiles(shellId: string): Promise<ShellFilesRoot> {
  const { data } = await apiClient.get<ShellFilesRoot>(`/api/v1/shells/${shellId}/files`)
  return data ?? { paths: [] }
}

export async function getShellFile(
  shellId: string,
  path: string,
  opts?: { download?: boolean; stat?: boolean }
): Promise<unknown> {
  const { data, headers } = await apiClient.get(`/api/v1/shells/${shellId}/files/${path}`, {
    params: opts,
    responseType: opts?.download ? 'blob' : 'json',
  })
  if (opts?.download && data instanceof Blob) {
    const name = (headers['content-disposition'] as string)?.match(/filename="?([^";]+)"?/)?.[1] ?? 'download'
    const a = document.createElement('a')
    a.href = URL.createObjectURL(data)
    a.download = name
    a.click()
    URL.revokeObjectURL(a.href)
    return undefined
  }
  return data
}

export async function putShellFile(
  shellId: string,
  path: string,
  body: Blob | File | string
): Promise<void> {
  await apiClient.put(`/api/v1/shells/${shellId}/files/${path}`, body, {
    headers: typeof body === 'string' ? { 'Content-Type': 'text/plain; charset=utf-8' } : undefined,
  })
}

export async function deleteShellFile(shellId: string, path: string): Promise<void> {
  await apiClient.delete(`/api/v1/shells/${shellId}/files/${path}`)
}
