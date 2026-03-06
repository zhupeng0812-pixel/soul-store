import { NativeModules, Platform } from 'react-native';

function normalizeUrl(value) {
  return typeof value === 'string' ? value.trim().replace(/\/$/, '') : '';
}

function getExpoDevServerOrigin() {
  if (Platform.OS === 'web' && typeof window !== 'undefined' && window.location?.origin) {
    return normalizeUrl(window.location.origin);
  }

  const scriptUrl = NativeModules?.SourceCode?.scriptURL;
  if (typeof scriptUrl !== 'string' || !scriptUrl.trim()) {
    return '';
  }

  try {
    const parsed = new URL(scriptUrl);
    if (!parsed.hostname) {
      return '';
    }
    return `${parsed.protocol}//${parsed.hostname}${parsed.port ? `:${parsed.port}` : ''}`;
  } catch {
    return '';
  }
}

function deriveApiUrl(serverUrl) {
  const normalized = normalizeUrl(serverUrl);
  if (!normalized) {
    return '';
  }

  try {
    const parsed = new URL(normalized);
    const apiPort = normalizeUrl(process.env.EXPO_PUBLIC_API_PORT) || '8000';
    parsed.port = apiPort;
    parsed.pathname = '';
    parsed.search = '';
    parsed.hash = '';
    return normalizeUrl(parsed.toString());
  } catch {
    return '';
  }
}

const configuredApiUrl = normalizeUrl(process.env.EXPO_PUBLIC_API_URL);
const configuredServerUrl = normalizeUrl(process.env.EXPO_PUBLIC_SERVER_URL);
const inferredServerUrl = getExpoDevServerOrigin();

// API 配置
// 优先使用显式 API 地址；未配置时，自动复用当前前端/Expo 所在主机 IP，并切到 API 端口。
export const API_BASE_URL =
  configuredApiUrl ||
  deriveApiUrl(configuredServerUrl) ||
  deriveApiUrl(inferredServerUrl) ||
  'http://127.0.0.1:8000';

// 应用配置
export const APP_CONFIG = {
  name: 'SoulStore',
  version: '1.0.0',
  minPasswordLength: 6,
  maxFileUploadSize: 10 * 1024 * 1024, // 10MB
  chatReconnectAttempts: 5,
  chatReconnectDelay: 3000, // 3秒
};

// 钉钉登录配置
export const DINGTALK_CONFIG = {
  enabled: true,
  appKey: process.env.EXPO_PUBLIC_DINGTALK_APP_KEY || '',
  redirectUri: process.env.EXPO_PUBLIC_DINGTALK_REDIRECT_URI || '',
};

// Shell 类型
export const SHELL_TYPES = {
  OPENCLAW: 'openclaw',
  NANOBOT: 'nanobot',
  GENERIC: 'generic',
};

// 部署状态
export const DEPLOY_STATUS = {
  PENDING: 'pending',
  CONFIGURING: 'configuring',
  DEPLOYED: 'deployed',
  FAILED: 'failed',
  STOPPED: 'stopped',
};

// 消息类型
export const MESSAGE_TYPES = {
  USER: 'user',
  ASSISTANT: 'assistant',
  SYSTEM: 'system',
  ERROR: 'error',
};
