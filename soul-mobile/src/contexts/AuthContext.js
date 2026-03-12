import React, { createContext, useContext, useEffect, useRef, useState } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { AppState, Linking, Platform } from 'react-native';
import Toast from 'react-native-toast-message';

import {
  exchangeMobileDingtalkLogin as apiExchangeMobileDingtalkLogin,
  login as apiLogin,
  dingtalkLogin as apiDingtalkLogin,
  logout as apiLogout,
  fetchMe,
  startMobileDingtalkLogin as apiStartMobileDingtalkLogin,
} from '../api/auth';
import { initToken, clearTokens } from '../api/client';
import { MOBILE_DINGTALK_SCHEME } from '../constants/config';

const AuthContext = createContext(null);

const USER_STORAGE_KEY = '@soul_user';
const DINGTALK_PENDING_LOGIN_KEY = '@soul_dingtalk_mobile_pending_login';
const DINGTALK_CONSUMED_CALLBACK_KEY = '@soul_dingtalk_mobile_consumed_callback';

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

  const handleDingtalkCallback = async (url, options = {}) => {
    const callback = parseDingtalkCallbackUrl(url);
    if (!callback) {
      return false;
    }

    const { showToast = true } = options;
    const callbackKey = `${callback.authCode}:${callback.state}`;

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
            setDingtalkMessage('等待钉钉授权完成。若你已取消授权，可重新发起登录。');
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
        setDingtalkStatus('waiting');
        setDingtalkMessage('若已完成钉钉授权，应用会自动继续登录；若已取消，可重新发起。');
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

  const startDingtalkLogin = async (orgId = null) => {
    if (isWeb) {
      const message = '当前 Web 运行环境不支持移动端钉钉跳转登录';
      setDingtalkStatus('error');
      setDingtalkMessage(message);
      return { success: false, error: message };
    }

    setDingtalkStatus('starting');
    setDingtalkMessage('正在打开钉钉授权...');

    try {
      const startResult = await apiStartMobileDingtalkLogin(orgId);
      const nextPendingLogin = {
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
