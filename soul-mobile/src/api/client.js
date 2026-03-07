import axios from 'axios';
import { getItemAsync, setItemAsync, deleteItemAsync } from '../utils/storage';
import { API_BASE_URL } from '../constants/config';
import Toast from 'react-native-toast-message';

// 创建 axios 实例
const apiClient = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Token 管理
const TOKEN_KEY = 'soul_access_token';
const REFRESH_TOKEN_KEY = 'soul_refresh_token';

export async function getAccessToken() {
  return await getItemAsync(TOKEN_KEY);
}

export async function getRefreshToken() {
  return await getItemAsync(REFRESH_TOKEN_KEY);
}

export async function setTokens(accessToken, refreshToken) {
  await setItemAsync(TOKEN_KEY, accessToken);
  await setItemAsync(REFRESH_TOKEN_KEY, refreshToken);
  apiClient.defaults.headers.common['Authorization'] = `Bearer ${accessToken}`;
}

export async function clearTokens() {
  await deleteItemAsync(TOKEN_KEY);
  await deleteItemAsync(REFRESH_TOKEN_KEY);
  delete apiClient.defaults.headers.common['Authorization'];
}

export async function setAccessToken(accessToken) {
  await setItemAsync(TOKEN_KEY, accessToken);
  apiClient.defaults.headers.common['Authorization'] = `Bearer ${accessToken}`;
}

// 初始化 Token
export async function initToken() {
  const token = await getAccessToken();
  if (token) {
    apiClient.defaults.headers.common['Authorization'] = `Bearer ${token}`;
  }
  return token;
}

// 刷新 Token
let refreshPromise = null;

async function doRefresh() {
  const refresh = await getRefreshToken();
  if (!refresh) throw new Error('No refresh token');
  
  const { data } = await axios.post(`${API_BASE_URL}/api/v1/auth/refresh`, {
    refresh_token: refresh,
  });
  
  await setTokens(data.access_token, data.refresh_token);
  return data.access_token;
}

export async function refreshAccessToken() {
  if (refreshPromise) return refreshPromise;
  refreshPromise = doRefresh();
  try {
    const token = await refreshPromise;
    return token;
  } finally {
    refreshPromise = null;
  }
}

// 请求拦截器
apiClient.interceptors.request.use(
  async (config) => {
    // 确保每个请求都带上最新的 token
    const token = await getAccessToken();
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// 响应拦截器
apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const { response, config } = error;
    const status = response?.status;

    // 处理 401 - Token 过期
    if (status === 401) {
      const original = config;
      if (!original || original._retry) {
        await clearTokens();
        return Promise.reject(error);
      }

      try {
        const token = await refreshAccessToken();
        original._retry = true;
        original.headers.Authorization = `Bearer ${token}`;
        return apiClient(original);
      } catch {
        await clearTokens();
        return Promise.reject(error);
      }
    }

    // 处理其他错误
    if (status === 403) {
      Toast.show({
        type: 'error',
        text1: '无权访问该资源',
      });
    } else if (status === 404) {
      Toast.show({
        type: 'error',
        text1: '请求的资源不存在',
      });
    } else if (status === 422) {
      const detail = response?.data?.detail;
      const msg = Array.isArray(detail) ? detail.join(', ') : (detail || '数据校验失败');
      Toast.show({
        type: 'error',
        text1: msg,
      });
    } else if (status >= 500) {
      Toast.show({
        type: 'error',
        text1: '服务器内部错误',
      });
    } else if (!response) {
      Toast.show({
        type: 'error',
        text1: '网络连接失败，请检查网络',
      });
    }

    return Promise.reject(error);
  }
);

export default apiClient;
