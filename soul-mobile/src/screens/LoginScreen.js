import React, { useEffect, useState } from 'react';
import {
  View,
  Text,
  Image,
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

import { getDingtalkConfig, getDingtalkLoginOptions } from '../api/auth';
import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';

export default function LoginScreen() {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();
  const {
    login,
    startDingtalkLogin,
    dingtalkStatus,
    dingtalkMessage,
    pendingDingtalkLogin,
  } = useAuth();

  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isDingtalkLoading, setIsDingtalkLoading] = useState(true);
  const [dingtalkEnabled, setDingtalkEnabled] = useState(false);
  const [dingtalkOptions, setDingtalkOptions] = useState([]);
  const [selectedDingtalkOrgId, setSelectedDingtalkOrgId] = useState(null);
  const [dingtalkConsent, setDingtalkConsent] = useState(false);

  useEffect(() => {
    let mounted = true;

    async function loadDingtalkOptions() {
      if (Platform.OS === 'web') {
        if (mounted) {
          setDingtalkEnabled(false);
          setIsDingtalkLoading(false);
        }
        return;
      }

      setIsDingtalkLoading(true);
      try {
        const optionsResponse = await getDingtalkLoginOptions();
        const organizations = optionsResponse?.organizations || [];
        if (!mounted) {
          return;
        }

        setDingtalkOptions(organizations);
        if (organizations.length > 0) {
          setDingtalkEnabled(true);
          if (organizations.length === 1) {
            setSelectedDingtalkOrgId(organizations[0].org_id);
          }
          return;
        }

        const config = await getDingtalkConfig();
        if (!mounted) {
          return;
        }
        setDingtalkEnabled(Boolean(config?.enabled));
      } catch (error) {
        if (!mounted) {
          return;
        }

        try {
          const config = await getDingtalkConfig();
          if (mounted) {
            setDingtalkEnabled(Boolean(config?.enabled));
          }
        } catch {
          if (mounted) {
            setDingtalkEnabled(false);
            setDingtalkOptions([]);
          }
        }
      } finally {
        if (mounted) {
          setIsDingtalkLoading(false);
        }
      }
    }

    loadDingtalkOptions();

    return () => {
      mounted = false;
    };
  }, []);

  const requiresOrgSelection = dingtalkOptions.length > 1;
  const showDingtalkSection = Platform.OS !== 'web' && dingtalkEnabled;
  const isDingtalkActionLoading =
    dingtalkStatus === 'starting' || dingtalkStatus === 'processing';
  const dingtalkButtonLabel =
    dingtalkStatus === 'waiting' || pendingDingtalkLogin ? '重新打开钉钉' : '钉钉登录';
  const styles = createStyles(theme);

  const dingtalkStatusCardStyle =
    dingtalkStatus === 'error'
      ? styles.dingtalkStatusError
      : (dingtalkStatus === 'waiting' || dingtalkStatus === 'processing' || pendingDingtalkLogin)
          ? styles.dingtalkStatusInfo
          : styles.dingtalkStatusNeutral;

  const handleLogin = async () => {
    if (!username.trim() || !password) {
      Toast.show({
        type: 'error',
        text1: '请输入用户名和密码',
      });
      return;
    }

    setIsLoading(true);

    try {
      const result = await login(username.trim(), password);
      setIsLoading(false);

      if (!result.success) {
        Toast.show({
          type: 'error',
          text1: '登录失败',
          text2: result.error,
        });
      } else {
        Toast.show({
          type: 'success',
          text1: '登录成功',
        });
      }
    } catch (error) {
      setIsLoading(false);
      Toast.show({
        type: 'error',
        text1: '登录异常',
        text2: error.message,
      });
    }
  };

  const handleDingtalkLogin = async () => {
    if (requiresOrgSelection && !selectedDingtalkOrgId) {
      Toast.show({
        type: 'error',
        text1: '请选择组织',
      });
      return;
    }

    if (!dingtalkConsent) {
      Toast.show({
        type: 'error',
        text1: '请先同意隐私说明',
        text2: '发起钉钉登录前，请先确认你同意使用钉钉登录能力。',
      });
      return;
    }

    await startDingtalkLogin(selectedDingtalkOrgId);
  };

  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === 'ios' ? 'padding' : 'height'}
      style={styles.container}
    >
      <ScrollView
        contentContainerStyle={[
          styles.scrollContent,
          {
            paddingTop: insets.top + theme.spacing.xl * 2,
            paddingBottom: theme.spacing.xl * 2,
          },
        ]}
        keyboardShouldPersistTaps="handled"
        showsVerticalScrollIndicator={false}
      >
        <View style={styles.logoContainer}>
          <Image
            source={require('../../assets/icon.png')}
            style={styles.logo}
            resizeMode="cover"
          />
          <Text style={styles.appName}>SoulStore</Text>
          <Text style={styles.appSubtitle}>让灵魂、技能与工作区真正连起来</Text>
        </View>

        <View style={styles.formCard}>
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
              onSubmitEditing={handleLogin}
            />
          </View>

          <TouchableOpacity
            style={[styles.loginButton, isLoading && styles.loginButtonDisabled]}
            onPress={handleLogin}
            disabled={isLoading}
            activeOpacity={0.82}
          >
            {isLoading ? (
              <ActivityIndicator color="#fff" />
            ) : (
              <Text style={styles.loginButtonText}>登录</Text>
            )}
          </TouchableOpacity>
        </View>

        {showDingtalkSection && (
          <View style={[styles.formCard, styles.dingtalkCard]}>
            <View style={styles.dingtalkHeader}>
              <Text style={styles.dingtalkTitle}>钉钉登录</Text>
              {isDingtalkLoading && <ActivityIndicator size="small" color={theme.colors.primary} />}
            </View>
            <Text style={styles.dingtalkSubtitle}>
              Android 端会优先尝试钉钉 SDK 登录，失败时自动回退到网页授权。
            </Text>

            {(dingtalkMessage || pendingDingtalkLogin) && (
              <View style={[styles.dingtalkStatusCard, dingtalkStatusCardStyle]}>
                <Text style={styles.dingtalkStatusText}>
                  {dingtalkMessage || '等待钉钉授权完成。'}
                </Text>
              </View>
            )}

            {requiresOrgSelection && (
              <View style={styles.orgSection}>
                <Text style={styles.inputLabel}>选择组织</Text>
                <View style={styles.orgList}>
                  {dingtalkOptions.map((item) => {
                    const selected = selectedDingtalkOrgId === item.org_id;
                    return (
                      <TouchableOpacity
                        key={item.org_id}
                        style={[
                          styles.orgChip,
                          selected && styles.orgChipSelected,
                        ]}
                        onPress={() => setSelectedDingtalkOrgId(item.org_id)}
                        activeOpacity={0.82}
                      >
                        <Text
                          style={[
                            styles.orgChipText,
                            selected && styles.orgChipTextSelected,
                          ]}
                        >
                          {item.org_name}
                        </Text>
                      </TouchableOpacity>
                    );
                  })}
                </View>
              </View>
            )}

            <TouchableOpacity
              style={styles.consentRow}
              onPress={() => setDingtalkConsent((value) => !value)}
              activeOpacity={0.82}
            >
              <View style={[styles.consentCheck, dingtalkConsent && styles.consentCheckSelected]}>
                {dingtalkConsent && <Text style={styles.consentCheckMark}>✓</Text>}
              </View>
              <Text style={styles.consentText}>
                我已阅读并同意应用隐私说明，并授权使用钉钉登录能力。
              </Text>
            </TouchableOpacity>

            <TouchableOpacity
              style={[
                styles.dingtalkButton,
                (isDingtalkLoading || isDingtalkActionLoading || !dingtalkConsent)
                  && styles.loginButtonDisabled,
              ]}
              onPress={handleDingtalkLogin}
              disabled={isDingtalkLoading || isDingtalkActionLoading || !dingtalkConsent}
              activeOpacity={0.82}
            >
              {isDingtalkActionLoading ? (
                <ActivityIndicator color="#fff" />
              ) : (
                <Text style={styles.loginButtonText}>{dingtalkButtonLabel}</Text>
              )}
            </TouchableOpacity>
          </View>
        )}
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
    paddingHorizontal: theme.spacing.lg,
    justifyContent: 'center',
  },
  logoContainer: {
    alignItems: 'center',
    marginBottom: theme.spacing.xl,
  },
  logo: {
    width: 80,
    height: 80,
    borderRadius: theme.borderRadius.xl,
    marginBottom: theme.spacing.md,
    shadowColor: theme.colors.primary,
    shadowOffset: { width: 0, height: 8 },
    shadowOpacity: 0.3,
    shadowRadius: 16,
    elevation: 6,
    overflow: 'hidden',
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
  formCard: {
    backgroundColor: theme.colors.surface,
    borderRadius: theme.borderRadius.xl,
    padding: theme.spacing.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  dingtalkCard: {
    marginTop: theme.spacing.lg,
  },
  inputContainer: {
    marginBottom: theme.spacing.lg,
  },
  inputLabel: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginBottom: theme.spacing.xs,
    fontWeight: '600',
  },
  input: {
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.borderRadius.md,
    padding: theme.spacing.md,
    fontSize: theme.typography.body.fontSize,
    color: theme.colors.text,
    backgroundColor: theme.colors.background,
  },
  loginButton: {
    backgroundColor: theme.colors.primary,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    alignItems: 'center',
    marginTop: theme.spacing.sm,
    shadowColor: theme.colors.primary,
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.25,
    shadowRadius: 8,
    elevation: 4,
  },
  dingtalkButton: {
    backgroundColor: '#1278ff',
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    alignItems: 'center',
    marginTop: theme.spacing.md,
    shadowColor: '#1278ff',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.25,
    shadowRadius: 8,
    elevation: 4,
  },
  loginButtonDisabled: {
    opacity: 0.6,
  },
  loginButtonText: {
    color: '#fff',
    fontSize: theme.typography.body.fontSize,
    fontWeight: '700',
  },
  dingtalkHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  dingtalkTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  dingtalkSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
  },
  dingtalkStatusCard: {
    marginTop: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    padding: theme.spacing.md,
    borderWidth: 1,
  },
  dingtalkStatusNeutral: {
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.background,
  },
  dingtalkStatusInfo: {
    borderColor: theme.colors.primary,
    backgroundColor: `${theme.colors.primary}14`,
  },
  dingtalkStatusError: {
    borderColor: '#d95c4f',
    backgroundColor: '#d95c4f14',
  },
  dingtalkStatusText: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
  },
  consentRow: {
    marginTop: theme.spacing.md,
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: theme.spacing.sm,
  },
  consentCheck: {
    width: 20,
    height: 20,
    borderRadius: 6,
    borderWidth: 1,
    borderColor: theme.colors.border,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.background,
    marginTop: 1,
  },
  consentCheckSelected: {
    borderColor: '#1278ff',
    backgroundColor: '#1278ff',
  },
  consentCheckMark: {
    color: '#fff',
    fontSize: 12,
    fontWeight: '700',
  },
  consentText: {
    flex: 1,
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    lineHeight: 20,
  },
  orgSection: {
    marginTop: theme.spacing.lg,
  },
  orgList: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
  },
  orgChip: {
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: 999,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    backgroundColor: theme.colors.background,
  },
  orgChipSelected: {
    borderColor: '#1278ff',
    backgroundColor: '#1278ff14',
  },
  orgChipText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    fontWeight: '600',
  },
  orgChipTextSelected: {
    color: '#1278ff',
  },
});
