// API 配置
// 开发时使用本地测试服务器，生产环境使用环境变量
export const API_BASE_URL = 
  process.env.EXPO_PUBLIC_API_URL || 
  'http://localhost:8000';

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
