import apiClient, { setTokens, clearTokens } from './client';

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
export async function dingtalkLogin(authCode) {
  const { data } = await apiClient.post('/auth/dingtalk', {
    auth_code: authCode,
  });
  await setTokens(data.access_token, data.refresh_token);
  return data;
}

// 获取钉钉配置
export async function getDingtalkConfig() {
  const { data } = await apiClient.get('/auth/dingtalk/config');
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
