import apiClient, { setTokens, clearTokens } from './client';

function buildOrgPayload(orgId) {
  return orgId ? { org_id: orgId } : {};
}

// 用户名密码登录
export async function login(username, password) {
  const { data } = await apiClient.post('/auth/login', {
    username,
    password,
  });
  await setTokens(data.access_token, data.refresh_token);
  return data;
}

// 钉钉登录
export async function dingtalkLogin(authCode, orgId = null) {
  const { data } = await apiClient.post('/auth/dingtalk', {
    auth_code: authCode,
    ...buildOrgPayload(orgId),
  });
  await setTokens(data.access_token, data.refresh_token);
  return data;
}

// 获取钉钉配置
export async function getDingtalkConfig(orgId = null) {
  const { data } = await apiClient.get('/auth/dingtalk/config', {
    params: buildOrgPayload(orgId),
  });
  return data;
}

// 获取公开钉钉登录组织
export async function getDingtalkLoginOptions() {
  const { data } = await apiClient.get('/auth/dingtalk/login-options');
  return data;
}

// 发起移动端钉钉登录
export async function startMobileDingtalkLogin(orgId = null) {
  const { data } = await apiClient.post('/auth/dingtalk/mobile/start', buildOrgPayload(orgId));
  return data;
}

// 完成移动端钉钉登录
export async function exchangeMobileDingtalkLogin(authCode, state) {
  const { data } = await apiClient.post('/auth/dingtalk/mobile/exchange', {
    auth_code: authCode,
    state,
  });
  await setTokens(data.access_token, data.refresh_token);
  return data;
}

// 退出登录
export async function logout() {
  try {
    await apiClient.post('/auth/logout');
  } finally {
    await clearTokens();
  }
}

// 获取当前用户信息
export async function fetchMe() {
  const { data } = await apiClient.get('/auth/me');
  return data;
}

// 本地退出（不调用API）
export async function logoutLocal() {
  await clearTokens();
}
