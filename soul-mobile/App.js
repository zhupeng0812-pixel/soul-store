import React, { useEffect } from 'react';
import { DarkTheme, DefaultTheme, NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';
import { createStackNavigator } from '@react-navigation/stack';
import { ActivityIndicator, Platform, StyleSheet, Text, View } from 'react-native';
import { StatusBar } from 'expo-status-bar';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';

import { AuthProvider, useAuth } from './src/contexts/AuthContext';
import { ThemeProvider, useTheme } from './src/contexts/ThemeContext';

import LoginScreen from './src/screens/LoginScreen';
import ShellsScreen from './src/screens/ShellsScreen';
import SettingsScreen from './src/screens/SettingsScreen';
import ChatScreen from './src/screens/ChatScreen';
import FileBrowserScreen from './src/screens/FileBrowserScreen';
import FileViewerScreen from './src/screens/FileViewerScreen';

// Web: use JS-based stack navigator to avoid react-native-screens flash.
// Native: use native stack for better performance.
const Stack = Platform.OS === 'web'
  ? createStackNavigator()
  : createNativeStackNavigator();

// Web: set initial background on html/body, respecting dark mode preference,
// to prevent white flash before React mounts and hydrates theme state.
if (Platform.OS === 'web' && typeof document !== 'undefined') {
  const s = document.createElement('style');
  s.textContent = `
    html, body, #root { background-color: #f3f8f3; }
    @media (prefers-color-scheme: dark) {
      html, body, #root { background-color: #1e1e1e; }
    }
  `;
  document.head.appendChild(s);
}

// Helper: sync html/body background to current theme (called from AppShell).
function syncWebBackground(surfaceColor) {
  if (Platform.OS === 'web' && typeof document !== 'undefined') {
    document.documentElement.style.backgroundColor = surfaceColor;
    document.body.style.backgroundColor = surfaceColor;
  }
}

function RootNavigator() {
  const { isLoggedIn, isLoading: authLoading } = useAuth();
  const { theme, isLoading: themeLoading } = useTheme();

  if (authLoading || themeLoading) {
    return (
      <View style={[styles.loadingContainer, { backgroundColor: theme.colors.background }]}>
        <ActivityIndicator size="large" color={theme.colors.primary} />
        <Text style={[styles.loadingText, { color: theme.colors.textSecondary }]}>
          正在加载...
        </Text>
      </View>
    );
  }

  // Build platform-specific screen options
  const screenOptions = Platform.OS === 'web'
    ? {
        headerShown: false,
        // JS stack uses animationEnabled + cardStyle instead of animation + contentStyle
        animationEnabled: false,
        cardStyle: { backgroundColor: theme.colors.surface },
        headerStyle: { backgroundColor: theme.colors.surface },
        headerTintColor: theme.colors.text,
        headerShadowVisible: false,
      }
    : {
        headerShown: false,
        animation: Platform.OS === 'android' ? 'slide_from_right' : 'default',
        contentStyle: { backgroundColor: theme.colors.surface },
        headerStyle: { backgroundColor: theme.colors.surface },
        headerTintColor: theme.colors.text,
        headerShadowVisible: false,
      };

  return (
    <Stack.Navigator screenOptions={screenOptions}>
      {!isLoggedIn ? (
        <Stack.Screen name="Login" component={LoginScreen} />
      ) : (
        <>
          <Stack.Screen name="Main" component={ShellsScreen} />
          <Stack.Screen
            name="Settings"
            component={SettingsScreen}
            options={{ headerShown: true, title: '设置' }}
          />
          <Stack.Screen
            name="Chat"
            component={ChatScreen}
            options={{ headerShown: false }}
          />
          <Stack.Screen
            name="FileBrowser"
            component={FileBrowserScreen}
            options={{ headerShown: false }}
          />
          <Stack.Screen
            name="FileViewer"
            component={FileViewerScreen}
            options={{ headerShown: false }}
          />
        </>
      )}
    </Stack.Navigator>
  );
}

function AppShell() {
  const { theme, isDark } = useTheme();

  // Keep html/body background in sync with current theme so any gap
  // between screen transitions shows the correct color (not white).
  useEffect(() => {
    syncWebBackground(theme.colors.surface);
  }, [theme.colors.surface]);

  const navigationTheme = {
    ...(isDark ? DarkTheme : DefaultTheme),
    colors: {
      ...(isDark ? DarkTheme.colors : DefaultTheme.colors),
      primary: theme.colors.primary,
      background: theme.colors.surface,
      card: theme.colors.surface,
      text: theme.colors.text,
      border: theme.colors.border,
      notification: theme.colors.primary,
    },
  };

  return (
    <SafeAreaProvider>
      <NavigationContainer theme={navigationTheme}>
        <StatusBar
          style={isDark ? 'light' : 'dark'}
          backgroundColor={theme.colors.surface}
          translucent={false}
        />
        <RootNavigator />
      </NavigationContainer>
      <Toast />
    </SafeAreaProvider>
  );
}

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <AppShell />
      </AuthProvider>
    </ThemeProvider>
  );
}

const styles = StyleSheet.create({
  loadingContainer: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  loadingText: {
    marginTop: 12,
    fontSize: 14,
  },
});
