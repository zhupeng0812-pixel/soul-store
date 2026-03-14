import { NativeModules, Platform } from 'react-native';

const MODULE_NAME = 'DingTalkAuth';
const nativeModule = NativeModules[MODULE_NAME];

function buildUnavailableError(message) {
  const error = new Error(message);
  error.code = 'DINGTALK_SDK_UNAVAILABLE';
  return error;
}

export function isDingtalkSdkLoginSupported() {
  return (
    Platform.OS === 'android'
    && typeof nativeModule?.startLogin === 'function'
    && typeof nativeModule?.consumePendingResult === 'function'
  );
}

export async function getDingtalkSdkStatus() {
  if (!isDingtalkSdkLoginSupported()) {
    return {
      available: false,
      installed: false,
      supportedApi: false,
    };
  }

  if (typeof nativeModule.getSdkStatus !== 'function') {
    return {
      available: true,
      installed: false,
      supportedApi: false,
    };
  }

  return nativeModule.getSdkStatus();
}

export async function startDingtalkSdkLogin(options) {
  if (!isDingtalkSdkLoginSupported()) {
    throw buildUnavailableError('当前 Android 构建未集成钉钉登录 SDK');
  }

  return nativeModule.startLogin(options);
}

export async function consumePendingDingtalkSdkResult() {
  if (!isDingtalkSdkLoginSupported()) {
    return null;
  }

  return nativeModule.consumePendingResult();
}
