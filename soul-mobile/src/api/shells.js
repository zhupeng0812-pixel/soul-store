import apiClient from './client';

// 获取 Shells 列表
export async function listShells() {
  const { data } = await apiClient.get('/shells');
  return Array.isArray(data) ? data : (data.items || []);
}

// 获取 Shell 详情
export async function getShell(id) {
  const { data } = await apiClient.get(`/shells/${id}`);
  return data;
}

// 创建 Shell
export async function createShell(body) {
  const { data } = await apiClient.post('/shells', body);
  return data;
}

// 更新 Shell
export async function updateShell(id, body) {
  const { data } = await apiClient.put(`/shells/${id}`, body);
  return data;
}

// 删除 Shell
export async function deleteShell(id) {
  await apiClient.delete(`/shells/${id}`);
}

// Shell 心跳上报
export async function shellHeartbeat(id, body) {
  const { data } = await apiClient.put(`/shells/${id}/heartbeat`, body);
  return data;
}

// ===== OpenClaw 特定 API =====

// 获取 OpenClaw 实例列表
export async function listOpenClawInstances() {
  const { data } = await apiClient.get('/shells/openclaw/list');
  return Array.isArray(data) ? data : (data.items || []);
}

// 获取 OpenClaw 实例详情
export async function getOpenClawInstance(id) {
  const { data } = await apiClient.get(`/shells/openclaw/${id}`);
  return data;
}

// 创建 OpenClaw 实例
export async function createOpenClawInstance(body) {
  const { data } = await apiClient.post('/shells/openclaw', body);
  return data;
}

// 更新 OpenClaw 实例
export async function updateOpenClawInstance(id, body) {
  const { data } = await apiClient.patch(`/shells/openclaw/${id}`, body);
  return data;
}

// 部署 OpenClaw 实例
export async function deployOpenClawInstance(id) {
  const { data } = await apiClient.post(`/shells/openclaw/${id}/deploy`);
  return data;
}

// 停止 OpenClaw 实例
export async function stopOpenClawInstance(id) {
  const { data } = await apiClient.post(`/shells/openclaw/${id}/stop`);
  return data;
}

// 重启 OpenClaw 实例
export async function restartOpenClawInstance(id) {
  const { data } = await apiClient.post(`/shells/openclaw/${id}/restart`);
  return data;
}

// 获取 OpenClaw 日志
export async function getOpenClawLogs(id, params = {}) {
  const { data } = await apiClient.get(`/shells/openclaw/${id}/logs`, { params });
  return data;
}

// 获取部署日志
export async function getDeployLogs(id) {
  const { data } = await apiClient.get(`/shells/openclaw/${id}/deploy-logs`);
  return data;
}
