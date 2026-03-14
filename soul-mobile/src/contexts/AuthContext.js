import React, { createContext, useContext, useEffect, useRef, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { AppState, Linking, Platform } from 'react-native';
import Toast from 'react-native-toast-message';

import {
  exchangeMobileDingtalkLogin as apiExchangeMobileDingtalkLogin,
  getDingtalkConfig,
  login as apiLogin,
  dingtalkLogin as apiDingtalkLogin,
  logout as apiLogout,
  fetchMe,
  startMobileDingtalkLogin as apiStartMobileDingtalkLogin,
} from '../api/auth';
import { initToken, clearTokens } from '../api/client';
import { MOBILE_DINGTALK_SCHEME } from '../constants/config';
import {
  consumePendingDingtalkSdkResult,
  getDingtalkSdkStatus,
  isDingtalkSdkLoginSupported,
  startDingtalkSdkLogin,
} from '../native/dingtalkAuth';

const AuthContext = createContext(null);

const USER_STORAGE_KEY = '@soul_user';
const DINGTALK_PENDING_LOGIN_KEY = '@soul_dingtalk_mobile_pending_login';
const DINGTALK_CONSUMED_CALLBACK_KEY = '@soul_dingtalk_mobile_consumed_callback';
const DINGTALK_SDK_PENDING_TTL_MS = 10 * 60 * 1000;

const isWeb = Platform.OS === 'web';

function extractErrorMessage(error, fallbackMessage) {
  const detail = error?.response?.data?.detail;
  if (Array.isArray(detail)) {
    return detail.join(', ');
  }
  if (typeof detail === 'string' && detail.trim()) {
    return detail;
  }
  if (typeof error?.message === 'string' && error.message.trim()) {
    return error.message;
  }
  return fallbackMessage;
}

function isExpiredPendingLogin(value) {
  if (!value?.expiresAt) {
    return false;
  }

  const expiresAt = Date.parse(value.expiresAt);
  return Number.isFinite(expiresAt) && expiresAt <= Date.now();
}

function buildRandomToken(prefix = '') {
  return `${prefix}${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

function buildDingtalkSdkState() {
  return `soulmobile-sdk-${buildRandomToken()}`;
}

function buildDingtalkSdkNonce() {
  return `nonce-${buildRandomToken()}`;
}

function buildConsumedCallbackKey(source, authCode, state, error = '') {
  return [source, authCode || '', state || '', error || ''].join(':');
}

function getPendingDingtalkWaitMessage(pendingLogin) {
  if (pendingLogin?.method === 'sdk') {
    return '若已完成钉钉授权，应用会自动继续登录；若已取消，可重新发起。';
  }
  return '等待钉钉授权完成。若你已取消授权，可重新发起登录。';
}

function getDingtalkSdkErrorMessage(result) {
  const errorCode = String(result?.error || '').trim();
  if (!errorCode) {
    return '钉钉登录失败';
  }
  if (errorCode === 'ERR_USER_CANCEL') {
    return '你已取消钉钉授权';
  }
  if (errorCode === 'ERR_AUTH_DENIED') {
    return '钉钉授权被拒绝';
  }
  return `钉钉授权失败：${errorCode}`;
}

function parseDingtalkCallbackUrl(url) {
  if (typeof url !== 'string' || !url.trim()) {
    return null;
  }

  try {
    const parsed = new URL(url);
    const scheme = parsed.protocol.replace(/:$/, '');
    if (scheme !== MOBILE_DINGTALK_SCHEME) {
      return null;
    }
    if (parsed.hostname !== 'auth' || parsed.pathname !== '/dingtalk') {
      return null;
    }

    const authCode = parsed.searchParams.get('authCode') || parsed.searchParams.get('code');
    const state = parsed.searchParams.get('state');
    if (!authCode || !state) {
      return null;
    }

    return {
      authCode,
      state,
      rawUrl: url,
    };
  } catch {
    return null;
  }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [dingtalkStatus, setDingtalkStatus] = useState('idle');
  const [dingtalkMessage, setDingtalkMessage] = useState('');
  const [pendingDingtalkLogin, setPendingDingtalkLogin] = useState(null);

  const appStateRef = useRef(AppState.currentState);
  const isHandlingDingtalkCallbackRef = useRef(false);
  const consumedDingtalkCallbackKeyRef = useRef('');
  const pendingDingtalkLoginRef = useRef(null);

  useEffect(() => {
    pendingDingtalkLoginRef.current = pendingDingtalkLogin;
  }, [pendingDingtalkLogin]);

  const persistPendingDingtalkLogin = async (nextPendingLogin) => {
    setPendingDingtalkLogin(nextPendingLogin);
    pendingDingtalkLoginRef.current = nextPendingLogin;
    if (nextPendingLogin) {
      await AsyncStorage.setItem(DINGTALK_PENDING_LOGIN_KEY, JSON.stringify(nextPendingLogin));
      return;
    }
    await AsyncStorage.removeItem(DINGTALK_PENDING_LOGIN_KEY);
  };

  const clearPendingDingtalkLogin = async () => {
    await persistPendingDingtalkLogin(null);
  };

  const rememberConsumedDingtalkCallback = async (callbackKey) => {
    consumedDingtalkCallbackKeyRef.current = callbackKey;
    if (callbackKey) {
      await AsyncStorage.setItem(DINGTALK_CONSUMED_CALLBACK_KEY, callbackKey);
      return;
    }
    await AsyncStorage.removeItem(DINGTALK_CONSUMED_CALLBACK_KEY);
  };

  const resetDingtalkNotice = () => {
    setDingtalkStatus('idle');
    setDingtalkMessage('');
  };

  const completeAuthenticatedSession = async () => {
    const me = await fetchMe();
    setUser(me);
    setIsLoggedIn(true);
    await AsyncStorage.setItem(USER_STORAGE_KEY, JSON.stringify(me));
    return me;
  };

  const handleDingtalkSdkResult = async (result, options = {}) => {
    if (!result) {
      return false;
    }

    const pendingLogin = pendingDingtalkLoginRef.current;
    if (!pendingLogin || pendingLogin.method !== 'sdk') {
      return false;
    }

    const { showToast = true } = options;
    const callbackKey = buildConsumedCallbackKey(
      'sdk',
      result.authCode,
      result.state,
      result.error,
    );

    if (
      isHandlingDingtalkCallbackRef.current ||
      consumedDingtalkCallbackKeyRef.current === callbackKey
    ) {
      return true;
    }

    isHandlingDingtalkCallbackRef.current = true;
    setDingtalkStatus('processing');
    setDingtalkMessage('正在完成钉钉登录...');

    try {
      if (!result.state || result.state !== pendingLogin.state) {
        throw new Error('钉钉授权返回状态不匹配，请重新发起登录');
      }

      if (result.error) {
        const message = getDingtalkSdkErrorMessage(result);
        await clearPendingDingtalkLogin();
        await rememberConsumedDingtalkCallback(callbackKey);
        setDingtalkStatus(result.error === 'ERR_USER_CANCEL' ? 'idle' : 'error');
        setDingtalkMessage(result.error === 'ERR_USER_CANCEL' ? '' : message);

        if (showToast) {
          Toast.show({
            type: result.error === 'ERR_USER_CANCEL' ? 'info' : 'error',
            text1: result.error === 'ERR_USER_CANCEL' ? '已取消钉钉授权' : '钉钉登录失败',
            text2: result.error === 'ERR_USER_CANCEL' ? '你可以重新发起钉钉登录。' : message,
          });
        }
        return true;
      }

      if (!result.authCode) {
        throw new Error('钉钉登录未返回有效授权码');
      }

      await apiDingtalkLogin(result.authCode, pendingLogin.orgId || null);
      await completeAuthenticatedSession();
      await clearPendingDingtalkLogin();
      await rememberConsumedDingtalkCallback(callbackKey);
      resetDingtalkNotice();
      if (showToast) {
        Toast.show({
          type: 'success',
          text1: '钉钉登录成功',
        });
      }
      return true;
    } catch (error) {
      const message = extractErrorMessage(error, '钉钉登录失败');
      await clearPendingDingtalkLogin();
      setDingtalkStatus('error');
      setDingtalkMessage(message);
      if (showToast) {
        Toast.show({
          type: 'error',
          text1: '钉钉登录失败',
          text2: message,
        });
      }
      return false;
    } finally {
      isHandlingDingtalkCallbackRef.current = false;
    }
  };

  const handleDingtalkCallback = async (url, options = {}) => {
    const callback = parseDingtalkCallbackUrl(url);
    if (!callback) {
      return false;
    }

    const { showToast = true } = options;
    const callbackKey = buildConsumedCallbackKey('h5', callback.authCode, callback.state);

    if (
      isHandlingDingtalkCallbackRef.current ||
      consumedDingtalkCallbackKeyRef.current === callbackKey
    ) {
      return true;
    }

    isHandlingDingtalkCallbackRef.current = true;
    setDingtalkStatus('processing');
    setDingtalkMessage('正在完成钉钉登录...');

    try {
      await apiExchangeMobileDingtalkLogin(callback.authCode, callback.state);
      await completeAuthenticatedSession();
      await clearPendingDingtalkLogin();
      await rememberConsumedDingtalkCallback(callbackKey);
      resetDingtalkNotice();
      if (showToast) {
        Toast.show({
          type: 'success',
          text1: '钉钉登录成功',
        });
      }
      return true;
    } catch (error) {
      const message = extractErrorMessage(error, '钉钉登录失败');
      await clearPendingDingtalkLogin();
      setDingtalkStatus('error');
      setDingtalkMessage(message);
      if (showToast) {
        Toast.show({
          type: 'error',
          text1: '钉钉登录失败',
          text2: message,
        });
      }
      return false;
    } finally {
      isHandlingDingtalkCallbackRef.current = false;
    }
  };

  const consumePendingSdkResultIfNeeded = async (options = {}) => {
    const pendingLogin = pendingDingtalkLoginRef.current;
    if (!pendingLogin || pendingLogin.method !== 'sdk' || Platform.OS !== 'android') {
      return false;
    }

    try {
      const result = await consumePendingDingtalkSdkResult();
      if (!result) {
        return false;
      }
      return await handleDingtalkSdkResult(result, options);
    } catch (error) {
      console.log('Consume DingTalk SDK result error:', error);
      return false;
    }
  };

  useEffect(() => {
    let mounted = true;

    async function init() {
      try {
        const token = await initToken();
        const storedPendingLoginRaw = await AsyncStorage.getItem(DINGTALK_PENDING_LOGIN_KEY);
        const storedConsumedCallbackKey =
          await AsyncStorage.getItem(DINGTALK_CONSUMED_CALLBACK_KEY);

        if (mounted && storedConsumedCallbackKey) {
          consumedDingtalkCallbackKeyRef.current = storedConsumedCallbackKey;
        }

        if (mounted && storedPendingLoginRaw) {
          const parsedPendingLogin = JSON.parse(storedPendingLoginRaw);
          if (isExpiredPendingLogin(parsedPendingLogin)) {
            await clearPendingDingtalkLogin();
          } else {
            setPendingDingtalkLogin(parsedPendingLogin);
            pendingDingtalkLoginRef.current = parsedPendingLogin;
            setDingtalkStatus('waiting');
            setDingtalkMessage(getPendingDingtalkWaitMessage(parsedPendingLogin));
          }
        }

        if (token) {
          const me = await fetchMe();
          if (mounted) {
            setUser(me);
            setIsLoggedIn(true);
          }
          await AsyncStorage.setItem(USER_STORAGE_KEY, JSON.stringify(me));
        } else {
          const cachedUser = await AsyncStorage.getItem(USER_STORAGE_KEY);
          if (mounted && cachedUser) {
            setUser(JSON.parse(cachedUser));
          }
        }

        if (!isWeb) {
          const initialUrl = await Linking.getInitialURL();
          if (initialUrl) {
            await handleDingtalkCallback(initialUrl, { showToast: false });
          }
          await consumePendingSdkResultIfNeeded({ showToast: false });
        }
      } catch (error) {
        console.log('Auth init error:', error);
        await clearTokens();
      } finally {
        if (mounted) {
          setIsLoading(false);
        }
      }
    }

    init();

    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    if (isWeb) {
      return undefined;
    }

    const urlSubscription = Linking.addEventListener('url', ({ url }) => {
      handleDingtalkCallback(url);
    });

    const appStateSubscription = AppState.addEventListener('change', (nextState) => {
      const previousState = appStateRef.current;
      appStateRef.current = nextState;

      if (
        previousState.match(/inactive|background/) &&
        nextState === 'active' &&
        pendingDingtalkLoginRef.current &&
        !isHandlingDingtalkCallbackRef.current
      ) {
        void consumePendingSdkResultIfNeeded().then((handled) => {
          if (handled) {
            return;
          }
          const pendingLogin = pendingDingtalkLoginRef.current;
          if (!pendingLogin) {
            return;
          }
          setDingtalkStatus('waiting');
          setDingtalkMessage(getPendingDingtalkWaitMessage(pendingLogin));
        });
      }
    });

    return () => {
      urlSubscription.remove();
      appStateSubscription.remove();
    };
  }, []);

  const login = async (username, password) => {
    setIsLoading(true);
    try {
      await apiLogin(username, password);
      await completeAuthenticatedSession();
      return { success: true };
    } catch (error) {
      return {
        success: false,
        error: extractErrorMessage(error, '登录失败'),
      };
    } finally {
      setIsLoading(false);
    }
  };

  const loginWithDingtalk = async (authCode, orgId = null) => {
    setIsLoading(true);
    try {
      await apiDingtalkLogin(authCode, orgId);
      await completeAuthenticatedSession();
      return { success: true };
    } catch (error) {
      return {
        success: false,
        error: extractErrorMessage(error, '钉钉登录失败'),
      };
    } finally {
      setIsLoading(false);
    }
  };

  const startDingtalkH5Login = async (orgId = null, options = {}) => {
    const { fallbackReason = '' } = options;

    setDingtalkStatus('starting');
    setDingtalkMessage(
      fallbackReason
        ? `${fallbackReason}，正在切换到网页授权...`
        : '正在打开钉钉授权...',
    );

    try {
      const startResult = await apiStartMobileDingtalkLogin(orgId);
      const nextPendingLogin = {
        method: 'h5',
        loginId: startResult.login_id,
        orgId: startResult.org_id || orgId || null,
        state: startResult.state,
        redirect: startResult.redirect,
        authUrl: startResult.auth_url,
        expiresAt: startResult.expires_at,
        startedAt: new Date().toISOString(),
      };

      await persistPendingDingtalkLogin(nextPendingLogin);
      await Linking.openURL(startResult.auth_url);
      setDingtalkStatus('waiting');
      setDingtalkMessage('已打开钉钉授权，请完成授权后返回 App。若已取消，可重新发起登录。');
      return { success: true, data: startResult };
    } catch (error) {
      const message = extractErrorMessage(error, '拉起钉钉登录失败');
      await clearPendingDingtalkLogin();
      setDingtalkStatus('error');
      setDingtalkMessage(message);
      Toast.show({
        type: 'error',
        text1: '钉钉登录失败',
        text2: message,
      });
      return { success: false, error: message };
    }
  };

  const startDingtalkSdkLoginFlow = async (orgId = null) => {
    const config = await getDingtalkConfig(orgId);
    if (!config?.enabled || !config?.app_key || !config?.redirect_uri) {
      throw new Error('当前组织未启用钉钉登录配置');
    }

    const sdkState = buildDingtalkSdkState();
    const sdkNonce = buildDingtalkSdkNonce();
    const expiresAt = new Date(Date.now() + DINGTALK_SDK_PENDING_TTL_MS).toISOString();
    const sdkStatus = await getDingtalkSdkStatus().catch(() => ({
      available: true,
      installed: false,
      supportedApi: false,
    }));

    const nextPendingLogin = {
      method: 'sdk',
      orgId: orgId || null,
      state: sdkState,
      appId: config.app_key,
      redirectUri: config.redirect_uri,
      scope: 'openid',
      expiresAt,
      startedAt: new Date().toISOString(),
    };

    await persistPendingDingtalkLogin(nextPendingLogin);
    await startDingtalkSdkLogin({
      appId: config.app_key,
      redirectUri: config.redirect_uri,
      state: sdkState,
      nonce: sdkNonce,
      scope: 'openid',
      responseType: 'code',
      prompt: 'consent',
    });

    setDingtalkStatus('waiting');
    setDingtalkMessage(
      sdkStatus.installed
        ? '已打开钉钉授权，请在钉钉中完成登录。'
        : '未检测到钉钉客户端，将尝试使用官方网页授权继续登录。',
    );

    return {
      success: true,
      data: {
        channel: 'sdk',
        installed: sdkStatus.installed,
        supportedApi: sdkStatus.supportedApi,
      },
    };
  };

  const startDingtalkLogin = async (orgId = null) => {
    if (isWeb) {
      const message = '当前 Web 运行环境不支持移动端钉钉跳转登录';
      setDingtalkStatus('error');
      setDingtalkMessage(message);
      return { success: false, error: message };
    }

    if (Platform.OS === 'android' && isDingtalkSdkLoginSupported()) {
      setDingtalkStatus('starting');
      setDingtalkMessage('正在打开钉钉授权...');

      try {
        return await startDingtalkSdkLoginFlow(orgId);
      } catch (error) {
        console.log('DingTalk SDK login fallback:', error);
        await clearPendingDingtalkLogin();
        const fallbackReason = extractErrorMessage(error, '钉钉 SDK 拉起失败');
        return await startDingtalkH5Login(orgId, { fallbackReason });
      }
    }

    return await startDingtalkH5Login(orgId);
  };

  const clearDingtalkLoginState = async () => {
    await clearPendingDingtalkLogin();
    await rememberConsumedDingtalkCallback('');
    resetDingtalkNotice();
  };

  const logout = async () => {
    setIsLoading(true);
    try {
      await apiLogout();
    } catch (error) {
      console.log('Logout error:', error);
    } finally {
      setUser(null);
      setIsLoggedIn(false);
      await AsyncStorage.removeItem(USER_STORAGE_KEY);
      await clearPendingDingtalkLogin();
      await rememberConsumedDingtalkCallback('');
      resetDingtalkNotice();
      setIsLoading(false);
    }
  };

  const refreshUser = async () => {
    try {
      const me = await fetchMe();
      setUser(me);
      await AsyncStorage.setItem(USER_STORAGE_KEY, JSON.stringify(me));
      return me;
    } catch (error) {
      console.log('Refresh user error:', error);
      throw error;
    }
  };

  const value = {
    user,
    isLoggedIn,
    isLoading,
    login,
    loginWithDingtalk,
    startDingtalkLogin,
    dingtalkStatus,
    dingtalkMessage,
    pendingDingtalkLogin,
    clearDingtalkLoginState,
    logout,
    refreshUser,
  };

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
}
