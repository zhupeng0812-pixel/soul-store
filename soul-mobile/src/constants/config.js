import Constants from 'expo-constants';
import { NativeModules, Platform } from 'react-native';

function normalizeUrl(value) {
  return typeof value === 'string' ? value.trim().replace(/\/$/, '') : '';
}

function normalizePort(value) {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return String(value);
  }

  return typeof value === 'string' ? value.trim() : '';
}

function getExpoExtra() {
  return Constants?.expoConfig?.extra
    || Constants?.manifest?.extra
    || Constants?.manifest2?.extra
    || {};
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
    const extra = getExpoExtra();
    const apiPort = normalizePort(extra.soulstoreCoreApiPort)
      || normalizePort(process.env.EXPO_PUBLIC_API_PORT)
      || '8000';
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
const primaryServerUrl = Platform.OS === 'web'
  ? (inferredServerUrl || configuredServerUrl)
  : (configuredServerUrl || inferredServerUrl);
const secondaryServerUrl = Platform.OS === 'web'
  ? configuredServerUrl
  : inferredServerUrl;

// API 配置
// 优先使用显式 API 地址。
// Web 端优先复用当前浏览器页面的 host；原生端优先复用 EXPO_PUBLIC_SERVER_URL / Expo 主机。
// 二者都会将端口切到 soulstore-core 当前配置的端口。
// 若拿不到 core 端口，最后才回退到 EXPO_PUBLIC_API_PORT / 8000。
export const API_BASE_URL =
  configuredApiUrl ||
  deriveApiUrl(primaryServerUrl) ||
  deriveApiUrl(secondaryServerUrl) ||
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
