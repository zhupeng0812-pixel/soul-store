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

function normalizeScheme(value) {
  if (typeof value !== 'string') {
    return '';
  }

  return value.trim().replace(/:\/?\/?$/, '').replace(/:$/, '');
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
const configuredMobileScheme = normalizeScheme(process.env.EXPO_PUBLIC_MOBILE_DINGTALK_SCHEME);
const expoScheme = normalizeScheme(Constants?.expoConfig?.scheme);
const primaryServerUrl = Platform.OS === 'web'
  ? (inferredServerUrl || configuredServerUrl)
  : (configuredServerUrl || inferredServerUrl);
const secondaryServerUrl = Platform.OS === 'web'
  ? configuredServerUrl
  : inferredServerUrl;

export const API_BASE_URL =
  configuredApiUrl ||
  deriveApiUrl(primaryServerUrl) ||
  deriveApiUrl(secondaryServerUrl) ||
  'https://soulstore.ciqtek.com';

export const MOBILE_DINGTALK_SCHEME = configuredMobileScheme || expoScheme || 'soulmobile';
export const MOBILE_DINGTALK_CALLBACK_URL = `${MOBILE_DINGTALK_SCHEME}://auth/dingtalk`;

export const APP_CONFIG = {
  name: 'SoulStore',
  version: '1.0.0',
  minPasswordLength: 6,
  maxFileUploadSize: 10 * 1024 * 1024,
  chatReconnectAttempts: 5,
  chatReconnectDelay: 3000,
};

export const SHELL_TYPES = {
  OPENCLAW: 'openclaw',
};

export const MESSAGE_TYPES = {
  USER: 'user',
  ASSISTANT: 'assistant',
  SYSTEM: 'system',
  ERROR: 'error',
};
