import React, { createContext, useContext, useState, useEffect } from 'react';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { login as apiLogin, dingtalkLogin as apiDingtalkLogin, logout as apiLogout, fetchMe } from '../api/auth';
import { initToken, clearTokens } from '../api/client';
import { Platform } from 'react-native';

const AuthContext = createContext(null);

const USER_STORAGE_KEY = '@soul_user';

// 检测是否在 Web 平台
const isWeb = Platform.OS === 'web';

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [isLoggedIn, setIsLoggedIn] = useState(false);

  // 初始化
  useEffect(() => {
    async function init() {
      try {
        // 初始化 token
        const token = await initToken();
        
        if (token) {
          // 获取用户信息
          const me = await fetchMe();
          setUser(me);
          setIsLoggedIn(true);
          
          // 缓存用户信息
          await AsyncStorage.setItem(USER_STORAGE_KEY, JSON.stringify(me));
        } else {
          // 尝试从缓存读取用户信息（用于离线展示）
          const cachedUser = await AsyncStorage.getItem(USER_STORAGE_KEY);
          if (cachedUser) {
            setUser(JSON.parse(cachedUser));
          }
        }
      } catch (error) {
        console.log('Auth init error:', error);
        // Token 可能过期，清除
        await clearTokens();
      } finally {
        setIsLoading(false);
      }
    }
    
    init();
  }, []);

  // 用户名密码登录
  const login = async (username, password) => {
    setIsLoading(true);
    try {
      await apiLogin(username, password);
      const me = await fetchMe();
      setUser(me);
      setIsLoggedIn(true);
      await AsyncStorage.setItem(USER_STORAGE_KEY, JSON.stringify(me));
      return { success: true };
    } catch (error) {
      return { 
        success: false, 
        error: error.response?.data?.detail || error.message || '登录失败'
      };
    } finally {
      setIsLoading(false);
    }
  };

  // 钉钉登录
  const loginWithDingtalk = async (authCode) => {
    setIsLoading(true);
    try {
      await apiDingtalkLogin(authCode);
      const me = await fetchMe();
      setUser(me);
      setIsLoggedIn(true);
      await AsyncStorage.setItem(USER_STORAGE_KEY, JSON.stringify(me));
      return { success: true };
    } catch (error) {
      return { 
        success: false, 
        error: error.response?.data?.detail || error.message || '钉钉登录失败'
      };
    } finally {
      setIsLoading(false);
    }
  };

  // 退出登录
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
      setIsLoading(false);
    }
  };

  // 刷新用户信息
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
