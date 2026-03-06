import apiClient, { getAccessToken } from './client';
import { API_BASE_URL } from '../constants/config';

// 获取文件列表
export async function listShellFiles(shellId, path = '') {
  const url = path 
    ? `/shells/${shellId}/files/${path}`
    : `/shells/${shellId}/files`;
  const { data } = await apiClient.get(url);
  return data;
}

// 获取文件内容
export async function getShellFile(shellId, path, options = {}) {
  const { download = false, stat = false } = options;
  const token = await getAccessToken();
  
  const params = new URLSearchParams();
  if (download) params.append('download', 'true');
  if (stat) params.append('stat', 'true');
  
  const url = `${API_BASE_URL}/api/v1/shells/${shellId}/files/${path}?${params.toString()}`;
  
  const response = await fetch(url, {
    headers: {
      'Authorization': `Bearer ${token}`,
    },
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
  
  // 如果是下载，返回 blob
  if (download) {
    const blob = await response.blob();
    const contentDisposition = response.headers.get('content-disposition');
    const filename = contentDisposition?.match(/filename="?([^"]+)"?/)?.[1] || 'download';
    return { blob, filename };
  }
  
  // 否则返回 JSON
  return await response.json();
}

// 上传/更新文件
export async function putShellFile(shellId, path, content) {
  const url = `${API_BASE_URL}/api/v1/shells/${shellId}/files/${path}`;
  const token = await getAccessToken();
  
  const response = await fetch(url, {
    method: 'PUT',
    headers: {
      'Content-Type': typeof content === 'string' 
        ? 'text/plain; charset=utf-8' 
        : 'application/octet-stream',
      'Authorization': `Bearer ${token}`,
    },
    body: content,
  });
  
  if (!response.ok) {
    throw new Error(`HTTP ${response.status}`);
  }
}

// 删除文件
export async function deleteShellFile(shellId, path) {
  await apiClient.delete(`/shells/${shellId}/files/${path}`);
}

// 创建文件夹
export async function createDirectory(shellId, path) {
  // 通过创建一个空文件来代表文件夹，或者使用特定的API
  // 这里假设服务器支持在路径后加斜杠表示文件夹
  await putShellFile(shellId, `${path}/.keep`, '');
}

// 获取文件下载 URL
export async function getFileDownloadUrl(shellId, path) {
  const token = await getAccessToken();
  return `${API_BASE_URL}/api/v1/shells/${shellId}/files/${path}?download=true&token=${token}`;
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
