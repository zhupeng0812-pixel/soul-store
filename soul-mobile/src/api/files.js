import { getAccessToken, refreshAccessToken } from './client';
import { API_BASE_URL } from '../constants/config';

function encodePath(path = '') {
  return path
    .split('/')
    .filter(Boolean)
    .map((segment) => encodeURIComponent(segment))
    .join('/');
}

function buildOpenClawFileUrl(instanceId, path = '', options = {}) {
  const { download = false, stat = false } = options;
  const encodedPath = encodePath(path);
  const baseUrl = `${API_BASE_URL}/api/v1/openclaw/${instanceId}/files`;
  const url = encodedPath ? `${baseUrl}/${encodedPath}` : baseUrl;
  const query = new URLSearchParams();

  if (download) query.append('download', 'true');
  if (stat) query.append('stat', 'true');

  const queryString = query.toString();
  return queryString ? `${url}?${queryString}` : url;
}

function normalizeEntries(entries = []) {
  return entries.map((item) => ({
    ...item,
    path: item.path || item.name,
    is_dir: item.is_dir ?? item.type === 'dir',
    size: item.size ?? null,
    type: item.type || (item.is_dir ? 'dir' : 'file'),
  }));
}

function normalizeDirectoryPayload(data) {
  if (data?.paths) {
    return {
      type: 'dir',
      entries: normalizeEntries(
        data.paths.map((root) => ({
          name: root.name,
          path: root.name,
          type: 'dir',
          is_root: true,
          real_path: root.path,
        }))
      ),
    };
  }

  if (data?.entries) {
    return {
      ...data,
      entries: normalizeEntries(data.entries),
    };
  }

  return data;
}

async function requestWithToken(url, token, options = {}) {
  const headers = {
    ...(options.headers || {}),
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  return await fetch(url, {
    ...options,
    headers,
  });
}

async function authorizedFetch(url, options = {}) {
  let token = await getAccessToken();
  let response = await requestWithToken(url, token, options);

  if (response.status === 401) {
    try {
      token = await refreshAccessToken();
      response = await requestWithToken(url, token, options);
    } catch {
      throw new Error('HTTP 401');
    }
  }

  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }

  return response;
}

// 获取文件列表
export async function listShellFiles(shellId, path = '') {
  const response = await authorizedFetch(buildOpenClawFileUrl(shellId, path));
  const data = await response.json();
  return normalizeDirectoryPayload(data);
}

// 获取文件内容
export async function getShellFile(shellId, path, options = {}) {
  const { download = false, stat = false } = options;
  const response = await authorizedFetch(buildOpenClawFileUrl(shellId, path, { download, stat }));

  if (download) {
    const blob = await response.blob();
    const contentDisposition = response.headers.get('content-disposition');
    const filename = contentDisposition?.match(/filename="?([^"]+)"?/)?.[1] || 'download';
    return { blob, filename };
  }

  const contentType = response.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    return normalizeDirectoryPayload(await response.json());
  }

  if (
    contentType.startsWith('text/') ||
    contentType.includes('markdown') ||
    contentType.includes('xml') ||
    contentType.includes('yaml') ||
    contentType.includes('javascript')
  ) {
    return await response.text();
  }

  return await response.blob();
}

// 上传/更新文件
export async function putShellFile(shellId, path, content, options = {}) {
  const { contentType } = options;
  const url = buildOpenClawFileUrl(shellId, path);
  await authorizedFetch(url, {
    method: 'PUT',
    headers: {
      'Content-Type': contentType || (typeof content === 'string'
        ? 'text/plain; charset=utf-8'
        : 'application/octet-stream'),
    },
    body: content,
  });
}

export async function uploadShellFile(shellId, path, fileUri, options = {}) {
  const fileResponse = await fetch(fileUri);
  if (!fileResponse.ok) {
    throw new Error('读取本地文件失败');
  }

  const blob = await fileResponse.blob();
  await putShellFile(shellId, path, blob, {
    contentType: options.contentType || blob.type || 'application/octet-stream',
  });
}

// 删除文件
export async function deleteShellFile(shellId, path) {
  await authorizedFetch(buildOpenClawFileUrl(shellId, path), {
    method: 'DELETE',
  });
}

// 创建文件夹
export async function createDirectory(shellId, path) {
  await authorizedFetch(buildOpenClawFileUrl(shellId, path), {
    method: 'POST',
  });
}

// 获取文件下载 URL
export async function getFileDownloadUrl(shellId, path) {
  const token = await getAccessToken();
  return {
    url: buildOpenClawFileUrl(shellId, path, { download: true }),
    headers: {
      Authorization: `Bearer ${token}`,
    },
  };
}

// 批量获取文件信息
export async function batchGetFileInfo(shellId, paths) {
  const results = await Promise.all(
    paths.map(async (path) => {
      try {
        const info = await getShellFile(shellId, path, { stat: true });
        return { path, ...info, success: true };
      } catch (error) {
        return { path, error: error.message, success: false };
      }
    })
  );
  return results;
}
