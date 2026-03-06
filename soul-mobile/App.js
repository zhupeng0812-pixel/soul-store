import React, { useEffect, useState } from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { StatusBar } from 'expo-status-bar';
import Toast from 'react-native-toast-message';

import { AuthProvider, useAuth } from './src/contexts/AuthContext';
import { ThemeProvider } from './src/contexts/ThemeContext';

// Screens
import LoginScreen from './src/screens/LoginScreen';
import MainTabs from './src/navigation/MainTabs';
import ChatScreen from './src/screens/ChatScreen';
import FileBrowserScreen from './src/screens/FileBrowserScreen';
import FileViewerScreen from './src/screens/FileViewerScreen';

const Stack = createNativeStackNavigator();

// 根导航组件
function RootNavigator() {
  const { isLoggedIn, isLoading } = useAuth();

  if (isLoading) {
    return null; // 或者返回一个加载屏
  }

  return (
    <Stack.Navigator screenOptions={{ headerShown: false }}>
      {!isLoggedIn ? (
        <Stack.Screen name="Login" component={LoginScreen} />
      ) : (
        <>
          <Stack.Screen name="Main" component={MainTabs} />
          <Stack.Screen 
            name="Chat" 
            component={ChatScreen}
            options={{ headerShown: true, title: '聊天' }}
          />
          <Stack.Screen 
            name="FileBrowser" 
            component={FileBrowserScreen}
            options={{ headerShown: true, title: '文件管理' }}
          />
          <Stack.Screen 
            name="FileViewer" 
            component={FileViewerScreen}
            options={{ headerShown: true, title: '文件详情' }}
          />
        </>
      )}
    </Stack.Navigator>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <NavigationContainer>
          <StatusBar style="auto" />
          <RootNavigator />
        </NavigationContainer>
        <Toast />
      </AuthProvider>
    </ThemeProvider>
  );
}
