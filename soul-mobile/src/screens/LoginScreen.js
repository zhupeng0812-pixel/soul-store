import React, { useState } from 'react';
import {
  View,
  Text,
  TextInput,
  TouchableOpacity,
  StyleSheet,
  KeyboardAvoidingView,
  Platform,
  ScrollView,
  ActivityIndicator,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';
import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import { APP_CONFIG, API_BASE_URL } from '../constants/config';
import { SurfaceCard } from '../components/ui/Cards';

export default function LoginScreen() {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();
  const { login } = useAuth();
  
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [activeTab, setActiveTab] = useState('password');
  const [debugInfo, setDebugInfo] = useState('');

  const handleLogin = async () => {
    if (!username.trim() || !password) {
      Toast.show({
        type: 'error',
        text1: '请输入用户名和密码',
      });
      return;
    }

    setIsLoading(true);
    setDebugInfo(`正在连接: ${API_BASE_URL}...`);
    
    try {
      const result = await login(username.trim(), password);
      setIsLoading(false);

      if (!result.success) {
        setDebugInfo(`登录失败: ${result.error}`);
        Toast.show({
          type: 'error',
          text1: '登录失败',
          text2: result.error,
        });
      } else {
        setDebugInfo('登录成功!');
        Toast.show({
          type: 'success',
          text1: '登录成功',
        });
      }
    } catch (error) {
      setIsLoading(false);
      setDebugInfo(`异常: ${error.message}`);
      Toast.show({
        type: 'error',
        text1: '登录异常',
        text2: error.message,
      });
    }
  };

  const handleDingtalkLogin = async () => {
    Toast.show({
      type: 'info',
      text1: '钉钉登录',
      text2: '请使用钉钉扫码登录（开发中）',
    });
  };

  const styles = createStyles(theme);

  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
      style={styles.container}
    >
      <ScrollView
        contentContainerStyle={[
          styles.scrollContent,
          {
            paddingTop: insets.top + theme.spacing.lg,
            paddingBottom: theme.spacing.xl * 2,
          },
        ]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <SurfaceCard theme={theme} style={styles.heroCard}>
          <View style={styles.logoContainer}>
            <View style={styles.logo}>
              <Text style={styles.logoText}>🌀</Text>
            </View>
            <Text style={styles.appName}>SoulStore</Text>
            <Text style={styles.appSubtitle}>AI 灵魂管理平台</Text>
          </View>
          <View style={styles.heroPills}>
            <View style={styles.heroPill}>
              <Text style={styles.heroPillLabel}>环境</Text>
              <Text style={styles.heroPillValue}>移动端</Text>
            </View>
            <View style={styles.heroPill}>
              <Text style={styles.heroPillLabel}>认证</Text>
              <Text style={styles.heroPillValue}>账号 / 钉钉</Text>
            </View>
            <View style={styles.heroPill}>
              <Text style={styles.heroPillLabel}>API</Text>
              <Text style={styles.heroPillValue} numberOfLines={1}>{API_BASE_URL.replace(/^https?:\/\//, '')}</Text>
            </View>
          </View>
        </SurfaceCard>

        <SurfaceCard theme={theme} style={styles.authCard}>
          <View style={styles.tabContainer}>
            <TouchableOpacity
              style={[styles.tab, activeTab === 'password' && styles.activeTab]}
              onPress={() => setActiveTab('password')}
            >
              <Text style={[
                styles.tabText,
                activeTab === 'password' && styles.activeTabText
              ]}>
                账号密码
              </Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={[styles.tab, activeTab === 'dingtalk' && styles.activeTab]}
              onPress={() => setActiveTab('dingtalk')}
            >
              <Text style={[
                styles.tabText,
                activeTab === 'dingtalk' && styles.activeTabText
              ]}>
                钉钉登录
              </Text>
            </TouchableOpacity>
          </View>

          {activeTab === 'password' ? (
            <View style={styles.form}>
              <View style={styles.inputContainer}>
                <Text style={styles.inputLabel}>用户名</Text>
                <TextInput
                  style={styles.input}
                  value={username}
                  onChangeText={setUsername}
                  placeholder="请输入用户名"
                  placeholderTextColor={theme.colors.textTertiary}
                  autoCapitalize="none"
                  autoCorrect={false}
                  editable={!isLoading}
                />
              </View>

              <View style={styles.inputContainer}>
                <Text style={styles.inputLabel}>密码</Text>
                <TextInput
                  style={styles.input}
                  value={password}
                  onChangeText={setPassword}
                  placeholder="请输入密码"
                  placeholderTextColor={theme.colors.textTertiary}
                  secureTextEntry
                  editable={!isLoading}
                />
              </View>

              <TouchableOpacity
                style={[styles.loginButton, isLoading && styles.loginButtonDisabled]}
                onPress={handleLogin}
                disabled={isLoading}
              >
                {isLoading ? (
                  <ActivityIndicator color="#fff" />
                ) : (
                  <Text style={styles.loginButtonText}>登录</Text>
                )}
              </TouchableOpacity>

              {debugInfo ? (
                <View style={styles.debugContainer}>
                  <Text style={styles.debugText}>{debugInfo}</Text>
                </View>
              ) : null}
            </View>
          ) : (
            <View style={styles.dingtalkContainer}>
              <View style={styles.qrPlaceholder}>
                <Text style={styles.qrIcon}>📱</Text>
                <Text style={styles.qrText}>请使用钉钉扫码登录</Text>
              </View>
              <TouchableOpacity
                style={[styles.dingtalkButton, styles.dingtalkButtonDisabled]}
                onPress={handleDingtalkLogin}
                disabled
              >
                <Text style={styles.dingtalkButtonText}>开发中</Text>
              </TouchableOpacity>
            </View>
          )}
        </SurfaceCard>

        <SurfaceCard theme={theme} style={styles.footerCard}>
          <Text style={styles.footer}>
            {APP_CONFIG.name} v{APP_CONFIG.version}
            {'\n'}API: {API_BASE_URL}
          </Text>
        </SurfaceCard>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const createStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.background,
  },
  scrollContent: {
    flexGrow: 1,
    padding: theme.spacing.lg,
  },
  heroCard: {
    marginBottom: theme.spacing.lg,
  },
  logoContainer: {
    alignItems: 'center',
    marginBottom: theme.spacing.lg,
  },
  logo: {
    width: 80,
    height: 80,
    borderRadius: theme.borderRadius.xl,
    backgroundColor: theme.colors.primary,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: theme.spacing.md,
  },
  logoText: {
    fontSize: 40,
  },
  appName: {
    ...theme.typography.h2,
    color: theme.colors.text,
    marginBottom: theme.spacing.xs,
  },
  appSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
  },
  heroPills: {
    flexDirection: 'row',
  },
  heroPill: {
    flex: 1,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.lg,
    backgroundColor: theme.colors.surface,
    borderWidth: 1,
    borderColor: theme.colors.border,
    marginRight: theme.spacing.sm,
  },
  heroPillLabel: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
  },
  heroPillValue: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
    marginTop: 4,
  },
  authCard: {
    width: '100%',
  },
  tabContainer: {
    flexDirection: 'row',
    marginBottom: theme.spacing.lg,
    backgroundColor: theme.colors.surface,
    borderRadius: theme.borderRadius.lg,
    padding: 4,
  },
  tab: {
    flex: 1,
    paddingVertical: theme.spacing.sm + 2,
    alignItems: 'center',
    borderRadius: theme.borderRadius.md,
  },
  activeTab: {
    backgroundColor: `${theme.colors.primary}14`,
  },
  tabText: {
    ...theme.typography.body,
    color: theme.colors.textSecondary,
  },
  activeTabText: {
    color: theme.colors.primary,
    fontWeight: '600',
  },
  form: {
    width: '100%',
  },
  inputContainer: {
    marginBottom: theme.spacing.lg,
  },
  inputLabel: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginBottom: theme.spacing.xs,
  },
  input: {
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.borderRadius.md,
    padding: theme.spacing.md,
    fontSize: theme.typography.body.fontSize,
    color: theme.colors.text,
    backgroundColor: theme.colors.surface,
  },
  loginButton: {
    backgroundColor: theme.colors.primary,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    alignItems: 'center',
    marginTop: theme.spacing.md,
  },
  loginButtonDisabled: {
    opacity: 0.6,
  },
  loginButtonText: {
    color: '#fff',
    fontSize: theme.typography.body.fontSize,
    fontWeight: '600',
  },
  debugContainer: {
    backgroundColor: theme.colors.surfaceVariant,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    marginTop: theme.spacing.lg,
  },
  debugText: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    fontFamily: Platform.OS === 'web' ? 'monospace' : 'Courier',
  },
  dingtalkContainer: {
    alignItems: 'center',
    paddingVertical: theme.spacing.sm,
  },
  qrPlaceholder: {
    width: 200,
    height: 200,
    backgroundColor: theme.colors.surfaceVariant,
    borderRadius: theme.borderRadius.lg,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: theme.spacing.lg,
  },
  qrIcon: {
    fontSize: 60,
    marginBottom: theme.spacing.sm,
  },
  qrText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
  },
  dingtalkButton: {
    backgroundColor: '#3370ff',
    paddingVertical: theme.spacing.md,
    paddingHorizontal: theme.spacing.xl,
    borderRadius: theme.borderRadius.md,
  },
  dingtalkButtonDisabled: {
    opacity: 0.6,
  },
  dingtalkButtonText: {
    color: '#fff',
    fontSize: theme.typography.body.fontSize,
    fontWeight: '600',
  },
  footerCard: {
    marginTop: theme.spacing.lg,
  },
  footer: {
    ...theme.typography.caption,
    color: theme.colors.textTertiary,
    textAlign: 'center',
  },
});
