import React, { useMemo, useState } from 'react';
import {
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  Alert,
  ActivityIndicator,
  Platform,
  Linking,
  Share,
} from 'react-native';
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as Clipboard from 'expo-clipboard';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';

import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import { APP_CONFIG, API_BASE_URL } from '../constants/config';
import { MetricPill, SectionCard, SurfaceCard } from '../components/ui/Cards';
import { ActionRow, QuickAction } from '../components/ui/Actions';

const USER_STORAGE_KEY = '@soul_user';

function getThemeModeLabel(mode) {
  switch (mode) {
    case 'light':
      return '浅色模式';
    case 'dark':
      return '深色模式';
    default:
      return '跟随系统';
  }
}

function getThemeModeDescription(mode) {
  switch (mode) {
    case 'light':
      return '保持明亮界面，适合白天使用';
    case 'dark':
      return '降低夜间刺眼感，适合暗环境';
    default:
      return '自动跟随系统外观切换';
  }
}

function getApiHostLabel() {
  return API_BASE_URL.replace(/^https?:\/\//, '');
}

function ThemeOption({ mode, currentMode, onPress, theme }) {
  const styles = createThemeOptionStyles(theme);
  const active = currentMode === mode;

  return (
    <TouchableOpacity
      style={[styles.container, active && styles.activeContainer]}
      onPress={() => onPress(mode)}
      activeOpacity={0.82}
    >
      <View style={styles.copy}>
        <Text style={[styles.title, active && styles.activeTitle]}>
          {getThemeModeLabel(mode)}
        </Text>
        <Text style={styles.subtitle}>
          {getThemeModeDescription(mode)}
        </Text>
      </View>
      <View style={[styles.radio, active && styles.radioActive]}>
        {active ? <View style={styles.radioDot} /> : null}
      </View>
    </TouchableOpacity>
  );
}

function InfoRow({ label, value, theme, multiline = false, onPress, hint = '点击复制', testID }) {
  const styles = createInfoRowStyles(theme);
  const content = (
    <>
      <View style={styles.copy}>
        <Text style={styles.label}>{label}</Text>
        <Text style={styles.value} numberOfLines={multiline ? undefined : 1}>
          {value || '未设置'}
        </Text>
      </View>
      {onPress ? (
        <Text style={styles.hint}>{hint}</Text>
      ) : null}
    </>
  );

  if (onPress) {
    return (
      <TouchableOpacity testID={testID} style={styles.container} onPress={onPress} activeOpacity={0.78}>
        {content}
      </TouchableOpacity>
    );
  }

  return (
    <View style={styles.container}>
      {content}
    </View>
  );
}

export default function SettingsScreen() {
  const insets = useSafeAreaInsets();
  const { theme, isDark, themeMode, setTheme } = useTheme();
  const { user, logout, refreshUser, isLoggedIn } = useAuth();
  const styles = createStyles(theme);

  const [isRefreshingProfile, setIsRefreshingProfile] = useState(false);
  const activeAppearanceLabel = useMemo(() => {
    if (themeMode === 'system') {
      return `跟随系统 · ${isDark ? '当前深色' : '当前浅色'}`;
    }
    return getThemeModeLabel(themeMode);
  }, [isDark, themeMode]);

  const diagnosticText = useMemo(() => (
    [
      `App: ${APP_CONFIG.name} ${APP_CONFIG.version}`,
      `Platform: ${Platform.OS}`,
      `Theme: ${themeMode}`,
      `Appearance: ${isDark ? 'dark' : 'light'}`,
      `API: ${API_BASE_URL}`,
      `User: ${user?.username || 'anonymous'}`,
      `Org: ${user?.org_id || 'none'}`,
      `Generated At: ${new Date().toISOString()}`,
    ].join('\n')
  ), [isDark, themeMode, user]);

  const accountSummaryText = useMemo(() => (
    [
      `Username: ${user?.username || 'anonymous'}`,
      `Display Name: ${user?.display_name || user?.username || '未设置'}`,
      `Email: ${user?.email || '未提供'}`,
      `Type: ${user?.type || '普通用户'}`,
      `Org: ${user?.org_id || '未加入组织'}`,
    ].join('\n')
  ), [user]);

  const copyValue = async (label, value, fallback = '未设置', previewValue) => {
    const normalizedValue = String(value ?? fallback).trim() || String(fallback);
    await Clipboard.setStringAsync(normalizedValue);
    Toast.show({
      type: 'success',
      text1: `${label}已复制`,
      text2: previewValue || normalizedValue,
    });
  };

  const handleSelectTheme = async (mode) => {
    await setTheme(mode);
    Toast.show({
      type: 'success',
      text1: '外观已更新',
      text2: getThemeModeLabel(mode),
    });
  };

  const handleRefreshProfile = async () => {
    setIsRefreshingProfile(true);
    try {
      await refreshUser();
      Toast.show({
        type: 'success',
        text1: '资料已刷新',
      });
    } catch (error) {
      Toast.show({
        type: 'error',
        text1: '刷新失败',
        text2: error.message || '无法获取最新资料',
      });
    } finally {
      setIsRefreshingProfile(false);
    }
  };

  const handleCopyApiUrl = async () => {
    await copyValue('API 地址', API_BASE_URL);
  };

  const handleCopyDiagnostics = async () => {
    await copyValue('诊断信息', diagnosticText, '未设置', `${APP_CONFIG.name} · ${user?.username || 'anonymous'}`);
  };

  const handleClearCachedProfile = () => {
    Alert.alert(
      '清理本地缓存',
      '这会清理本地缓存的用户资料，不会影响当前登录状态。',
      [
        { text: '取消', style: 'cancel' },
        {
          text: '清理',
          style: 'destructive',
          onPress: async () => {
            await AsyncStorage.removeItem(USER_STORAGE_KEY);
            Toast.show({
              type: 'success',
              text1: '本地资料缓存已清理',
            });
          },
        },
      ]
    );
  };

  const handleResetTheme = async () => {
    await setTheme('system');
    Toast.show({
      type: 'success',
      text1: '主题已重置',
      text2: '已恢复为跟随系统',
    });
  };

  const handleAbout = () => {
    const aboutText = [
      `${APP_CONFIG.name} v${APP_CONFIG.version}`,
      'AI 灵魂管理平台移动端',
      '',
      `运行平台：${Platform.OS}`,
      `当前 API：${API_BASE_URL}`,
    ].join('\n');

    Alert.alert(
      '关于 SoulStore',
      aboutText,
      [
        {
          text: '复制版本信息',
          onPress: () => {
            void copyValue('版本信息', aboutText, '未设置', `${APP_CONFIG.name} v${APP_CONFIG.version}`);
          },
        },
        { text: '知道了' },
      ]
    );
  };

  const handleCopyAccountSummary = async () => {
    await copyValue('账户摘要', accountSummaryText, '未设置', user?.username || 'anonymous');
  };

  const handleShareDiagnostics = async () => {
    try {
      await Share.share({
        title: 'SoulStore 诊断信息',
        message: diagnosticText,
      });
      Toast.show({
        type: 'success',
        text1: '诊断信息已发起分享',
      });
    } catch (error) {
      console.log('Share diagnostics error:', error);
      await Clipboard.setStringAsync(diagnosticText);
      Toast.show({
        type: 'info',
        text1: '当前设备不支持分享',
        text2: '诊断信息已复制',
      });
    }
  };

  const handleCheckSession = async () => {
    const startedAt = Date.now();
    try {
      const latestUser = await refreshUser();
      Toast.show({
        type: 'success',
        text1: '登录会话有效',
        text2: `${latestUser?.username || user?.username || '当前用户'} · ${Date.now() - startedAt}ms`,
      });
    } catch (error) {
      Toast.show({
        type: 'error',
        text1: '登录会话校验失败',
        text2: error.message || '请重新登录后再试',
      });
    }
  };

  const handleOpenApiDocs = async () => {
    const docsUrl = `${API_BASE_URL}/docs`;

    try {
      const canOpen = await Linking.canOpenURL(docsUrl);
      if (!canOpen) {
        throw new Error('cannot-open');
      }
      await Linking.openURL(docsUrl);
      Toast.show({
        type: 'success',
        text1: '已打开 API 文档',
        text2: docsUrl,
      });
    } catch (error) {
      console.log('Open API docs error:', error);
      await Clipboard.setStringAsync(docsUrl);
      Toast.show({
        type: 'info',
        text1: '当前环境无法直接打开',
        text2: 'API 文档地址已复制',
      });
    }
  };

  const handleLogout = () => {
    Alert.alert(
      '确认退出',
      '退出后会清除本地登录态，需要重新登录才能访问实例和文件。',
      [
        { text: '取消', style: 'cancel' },
        {
          text: '退出登录',
          style: 'destructive',
          onPress: async () => {
            await logout();
            Toast.show({
              type: 'success',
              text1: '已退出登录',
            });
          },
        },
      ]
    );
  };

  return (
    <ScrollView
      style={styles.container}
      contentContainerStyle={[
        styles.content,
        {
          paddingTop: insets.top + theme.spacing.md,
          paddingBottom: Math.max(insets.bottom, theme.spacing.xl) + 48,
        },
      ]}
      showsVerticalScrollIndicator={false}
    >
      <SurfaceCard theme={theme} style={styles.heroCard} elevated>
        <View style={styles.heroTop}>
          <View style={styles.avatar}>
            <Text style={styles.avatarText}>
              {user?.display_name?.[0] || user?.username?.[0] || '?'}
            </Text>
          </View>
          <View style={styles.heroCopy}>
            <Text style={styles.heroName}>
              {user?.display_name || user?.username || '未登录用户'}
            </Text>
            <Text style={styles.heroMeta}>
              @{user?.username || 'anonymous'}
            </Text>
          </View>
          <TouchableOpacity
            style={styles.heroRefreshButton}
            onPress={handleRefreshProfile}
            activeOpacity={0.82}
            disabled={isRefreshingProfile}
          >
            {isRefreshingProfile ? (
              <ActivityIndicator size="small" color={theme.colors.primary} />
            ) : (
              <Text style={styles.heroRefreshText}>刷新</Text>
            )}
          </TouchableOpacity>
        </View>

        <Text style={styles.heroDescription}>
          管理账号、外观偏好和本地环境信息，保持移动端使用体验一致。
        </Text>

        <View style={styles.heroPills}>
          <MetricPill
            label="组织"
            value={user?.org_id ? '已加入' : '未加入'}
            theme={theme}
            style={styles.heroPill}
          />
          <MetricPill
            label="主题"
            value={activeAppearanceLabel}
            theme={theme}
            accentColor={theme.colors.primary}
            style={styles.heroPill}
          />
          <MetricPill
            label="API"
            value={getApiHostLabel()}
            theme={theme}
            accentColor={theme.colors.info}
          />
        </View>
      </SurfaceCard>

      <View style={styles.quickActions}>
        <QuickAction
          icon="🔄"
          title="刷新资料"
          subtitle="同步当前用户信息"
          onPress={handleRefreshProfile}
          theme={theme}
          disabled={isRefreshingProfile}
        />
        <QuickAction
          icon="📋"
          title="复制 API"
          subtitle="拷贝当前服务地址"
          onPress={handleCopyApiUrl}
          theme={theme}
        />
        <QuickAction
          icon="🧾"
          title="诊断信息"
          subtitle="复制调试上下文"
          onPress={handleCopyDiagnostics}
          theme={theme}
        />
      </View>

      <SectionCard
        title="外观偏好"
        subtitle="切换主题模式，移动端会立即应用到整个界面。"
        theme={theme}
        style={styles.sectionCard}
      >
        <ThemeOption mode="system" currentMode={themeMode} onPress={handleSelectTheme} theme={theme} />
        <ThemeOption mode="light" currentMode={themeMode} onPress={handleSelectTheme} theme={theme} />
        <ThemeOption mode="dark" currentMode={themeMode} onPress={handleSelectTheme} theme={theme} />
        <ActionRow
          icon="♻️"
          title="恢复跟随系统"
          subtitle="快速把外观偏好重置为系统默认"
          onPress={handleResetTheme}
          theme={theme}
        />
      </SectionCard>

      <SectionCard
        title="账户与会话"
        subtitle="展示当前登录信息与组织归属，点按字段可快速复制。"
        theme={theme}
        style={styles.sectionCard}
      >
        <InfoRow label="登录状态" value={isLoggedIn ? '已登录' : '未登录'} theme={theme} />
        <InfoRow testID="info-row-username" label="用户名" value={user?.username} theme={theme} onPress={() => void copyValue('用户名', user?.username, 'anonymous')} />
        <InfoRow testID="info-row-display-name" label="显示名称" value={user?.display_name || user?.username} theme={theme} onPress={() => void copyValue('显示名称', user?.display_name || user?.username, '未设置')} />
        <InfoRow testID="info-row-email" label="邮箱" value={user?.email || '未提供'} theme={theme} onPress={() => void copyValue('邮箱', user?.email, '未提供')} />
        <InfoRow testID="info-row-user-type" label="用户类型" value={user?.type || '普通用户'} theme={theme} onPress={() => void copyValue('用户类型', user?.type, '普通用户')} />
        <InfoRow testID="info-row-org-id" label="组织 ID" value={user?.org_id || '未加入组织'} theme={theme} multiline onPress={() => void copyValue('组织 ID', user?.org_id, '未加入组织')} />
        <ActionRow
          testID="action-copy-account-summary"
          icon="🪪"
          title="复制账户摘要"
          subtitle="将用户名、邮箱和组织归属整理后一次复制"
          onPress={handleCopyAccountSummary}
          theme={theme}
        />
        <ActionRow
          testID="action-check-session"
          icon="🔐"
          title="检查登录会话"
          subtitle="验证 token 是否仍可用，并同步一次最新账户信息"
          onPress={handleCheckSession}
          theme={theme}
        />
      </SectionCard>

      <SectionCard
        title="应用与诊断"
        subtitle="查看版本、环境与常用维护操作，信息项支持点击复制。"
        theme={theme}
        style={styles.sectionCard}
      >
        <InfoRow testID="info-row-app-version" label="应用版本" value={APP_CONFIG.version} theme={theme} onPress={() => void copyValue('应用版本', APP_CONFIG.version)} />
        <InfoRow testID="info-row-platform" label="运行平台" value={Platform.OS} theme={theme} onPress={() => void copyValue('运行平台', Platform.OS)} />
        <InfoRow testID="info-row-api" label="当前 API" value={API_BASE_URL} theme={theme} multiline onPress={handleCopyApiUrl} />
        <ActionRow
          testID="action-clear-cached-profile"
          icon="🧹"
          title="清理本地资料缓存"
          subtitle="移除缓存的用户资料，下次将重新从服务端同步"
          onPress={handleClearCachedProfile}
          theme={theme}
        />
        <ActionRow
          testID="action-about"
          icon="ℹ️"
          title="关于 SoulStore"
          subtitle="查看版本与当前环境信息"
          onPress={handleAbout}
          theme={theme}
        />
        <ActionRow
          testID="action-share-diagnostics"
          icon="📤"
          title="分享诊断信息"
          subtitle="把当前应用、主题和账号上下文发给同事或自己"
          onPress={handleShareDiagnostics}
          theme={theme}
        />
        <ActionRow
          testID="action-open-api-docs"
          icon="🌐"
          title="打开 API 文档"
          subtitle="尝试直接打开当前服务的 `/docs`，失败时自动复制地址"
          onPress={handleOpenApiDocs}
          theme={theme}
        />
      </SectionCard>

      <View style={styles.dangerCard}>
        <Text style={styles.dangerTitle}>危险操作</Text>
        <Text style={styles.dangerSubtitle}>
          退出后将返回登录页，当前会话需要重新认证。
        </Text>
        <TouchableOpacity style={styles.logoutButton} onPress={handleLogout} activeOpacity={0.84}>
          <Text style={styles.logoutButtonText}>退出登录</Text>
        </TouchableOpacity>
      </View>
    </ScrollView>
  );
}

const createStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.surface,
  },
  content: {
    paddingHorizontal: theme.spacing.md,
  },
  heroCard: {
    marginBottom: 0,
  },
  heroTop: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  avatar: {
    width: 68,
    height: 68,
    borderRadius: 24,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.primary,
    marginRight: theme.spacing.md,
  },
  avatarText: {
    color: '#fff',
    fontSize: 28,
    fontWeight: '700',
  },
  heroCopy: {
    flex: 1,
    minWidth: 0,
  },
  heroName: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  heroMeta: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: 4,
  },
  heroRefreshButton: {
    minWidth: 64,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: 10,
    borderRadius: 999,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  heroRefreshText: {
    ...theme.typography.bodySmall,
    color: theme.colors.primary,
    fontWeight: '700',
  },
  heroDescription: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    lineHeight: 20,
    marginTop: theme.spacing.md,
  },
  heroPills: {
    flexDirection: 'row',
    marginTop: theme.spacing.md,
  },
  heroPill: {
    marginRight: theme.spacing.sm,
  },
  quickActions: {
    flexDirection: 'row',
    marginTop: theme.spacing.lg,
    marginBottom: theme.spacing.sm,
  },
  dangerCard: {
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.xl,
    padding: theme.spacing.lg,
    borderWidth: 1,
    borderColor: `${theme.colors.error}30`,
    marginTop: theme.spacing.lg,
  },
  dangerTitle: {
    ...theme.typography.body,
    color: theme.colors.error,
    fontWeight: '700',
  },
  dangerSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
    lineHeight: 20,
  },
  logoutButton: {
    marginTop: theme.spacing.md,
    paddingVertical: theme.spacing.md,
    borderRadius: theme.borderRadius.lg,
    alignItems: 'center',
    backgroundColor: `${theme.colors.error}18`,
  },
  logoutButtonText: {
    ...theme.typography.body,
    color: theme.colors.error,
    fontWeight: '700',
  },
  sectionCard: {
    marginTop: theme.spacing.lg,
  },
});

const createThemeOptionStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.surface,
  },
  activeContainer: {
    borderColor: theme.colors.primary,
    backgroundColor: `${theme.colors.primary}10`,
  },
  copy: {
    flex: 1,
    paddingRight: theme.spacing.md,
  },
  title: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  activeTitle: {
    color: theme.colors.primary,
  },
  subtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
    lineHeight: 18,
  },
  radio: {
    width: 20,
    height: 20,
    borderRadius: 10,
    borderWidth: 1.5,
    borderColor: theme.colors.border,
    alignItems: 'center',
    justifyContent: 'center',
  },
  radioActive: {
    borderColor: theme.colors.primary,
  },
  radioDot: {
    width: 10,
    height: 10,
    borderRadius: 5,
    backgroundColor: theme.colors.primary,
  },
});

const createInfoRowStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingVertical: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  copy: {
    flex: 1,
    minWidth: 0,
    paddingRight: theme.spacing.md,
  },
  label: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginBottom: 4,
  },
  value: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    lineHeight: 20,
  },
  hint: {
    ...theme.typography.caption,
    color: theme.colors.primary,
    fontWeight: '700',
  },
});
