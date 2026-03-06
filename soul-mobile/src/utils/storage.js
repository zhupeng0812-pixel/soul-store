import * as SecureStore from 'expo-secure-store';
import AsyncStorage from '@react-native-async-storage/async-storage';
import { Platform } from 'react-native';

// 检测是否在 Web 平台
const isWeb = Platform.OS === 'web';

/**
 * 跨平台存储封装
 * Web 平台使用 AsyncStorage，移动端使用 SecureStore
 */

export async function getItemAsync(key) {
  if (isWeb) {
    return await AsyncStorage.getItem(key);
  }
  return await SecureStore.getItemAsync(key);
}

export async function setItemAsync(key, value) {
  if (isWeb) {
    return await AsyncStorage.setItem(key, value);
  }
  return await SecureStore.setItemAsync(key, value);
}

export async function deleteItemAsync(key) {
  if (isWeb) {
    return await AsyncStorage.removeItem(key);
  }
  return await SecureStore.deleteItemAsync(key);
}
