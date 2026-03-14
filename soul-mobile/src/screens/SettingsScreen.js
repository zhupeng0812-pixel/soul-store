import React, { useMemo } from 'react';
import {
  View,
  Text,
  Image,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  Alert,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';

import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import { APP_CONFIG } from '../constants/config';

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

function InfoRow({ label, value, theme }) {
  const styles = createInfoRowStyles(theme);

  return (
    <View style={styles.container}>
      <Text style={styles.label}>{label}</Text>
      <Text style={styles.value} numberOfLines={1}>{value || '未设置'}</Text>
    </View>
  );
}

export default function SettingsScreen() {
  const insets = useSafeAreaInsets();
  const { theme, isDark, themeMode, setTheme } = useTheme();
  const { user, logout } = useAuth();
  const styles = createStyles(theme);

  const activeAppearanceLabel = useMemo(() => {
    if (themeMode === 'system') {
      return `跟随系统 · ${isDark ? '当前深色' : '当前浅色'}`;
    }
    return getThemeModeLabel(themeMode);
  }, [isDark, themeMode]);

  const handleSelectTheme = async (mode) => {
    await setTheme(mode);
    Toast.show({
      type: 'success',
      text1: '外观已更新',
      text2: getThemeModeLabel(mode),
    });
  };

  const handleLogout = () => {
    Alert.alert(
      '确认退出',
      '退出后需要重新登录才能访问。',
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
      {/* Profile Card */}
      <View style={styles.profileCard}>
        <Image
          source={require('../../assets/icon.png')}
          style={styles.avatar}
          resizeMode="cover"
        />
        <Text style={styles.profileName}>
          {user?.display_name || user?.username || '未登录'}
        </Text>
        <Text style={styles.profileMeta}>
          @{user?.username || 'anonymous'}
        </Text>
      </View>

      {/* Account Info */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>账户信息</Text>
        <View style={styles.sectionContent}>
          <InfoRow label="用户名" value={user?.username} theme={theme} />
          <InfoRow label="显示名称" value={user?.display_name || user?.username} theme={theme} />
          <InfoRow label="邮箱" value={user?.email || '未提供'} theme={theme} />
          <InfoRow label="用户类型" value={user?.type || '普通用户'} theme={theme} />
          <InfoRow label="组织" value={user?.org_id || '未加入组织'} theme={theme} />
        </View>
      </View>

      {/* Theme */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>外观偏好</Text>
        <Text style={styles.sectionSubtitle}>当前：{activeAppearanceLabel}</Text>
        <View style={styles.themeOptions}>
          <ThemeOption mode="system" currentMode={themeMode} onPress={handleSelectTheme} theme={theme} />
          <ThemeOption mode="light" currentMode={themeMode} onPress={handleSelectTheme} theme={theme} />
          <ThemeOption mode="dark" currentMode={themeMode} onPress={handleSelectTheme} theme={theme} />
        </View>
      </View>

      {/* About */}
      <View style={styles.section}>
        <Text style={styles.sectionTitle}>关于</Text>
        <View style={styles.sectionContent}>
          <InfoRow label="版本" value={`${APP_CONFIG.name} v${APP_CONFIG.version}`} theme={theme} />
        </View>
      </View>

      {/* Logout */}
      <TouchableOpacity style={styles.logoutButton} onPress={handleLogout} activeOpacity={0.82}>
        <Text style={styles.logoutButtonText}>退出登录</Text>
      </TouchableOpacity>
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
  profileCard: {
    alignItems: 'center',
    paddingVertical: theme.spacing.xl,
    paddingHorizontal: theme.spacing.lg,
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.xl,
    borderWidth: 1,
    borderColor: theme.colors.border,
    marginBottom: theme.spacing.lg,
  },
  avatar: {
    width: 72,
    height: 72,
    borderRadius: 24,
    marginBottom: theme.spacing.md,
    shadowColor: theme.colors.primary,
    shadowOffset: { width: 0, height: 6 },
    shadowOpacity: 0.25,
    shadowRadius: 12,
    elevation: 4,
    overflow: 'hidden',
  },
  profileName: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  profileMeta: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
  },
  section: {
    marginBottom: theme.spacing.lg,
  },
  sectionTitle: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
    marginBottom: theme.spacing.xs,
    paddingHorizontal: theme.spacing.xs,
  },
  sectionSubtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginBottom: theme.spacing.md,
    paddingHorizontal: theme.spacing.xs,
  },
  sectionContent: {
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.xl,
    borderWidth: 1,
    borderColor: theme.colors.border,
    overflow: 'hidden',
  },
  themeOptions: {
    gap: theme.spacing.sm,
  },
  logoutButton: {
    paddingVertical: theme.spacing.md,
    borderRadius: theme.borderRadius.lg,
    alignItems: 'center',
    backgroundColor: `${theme.colors.error}14`,
    borderWidth: 1,
    borderColor: `${theme.colors.error}26`,
    marginTop: theme.spacing.sm,
  },
  logoutButtonText: {
    ...theme.typography.body,
    color: theme.colors.error,
    fontWeight: '700',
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
    backgroundColor: theme.colors.background,
  },
  activeContainer: {
    borderColor: theme.colors.primary,
    backgroundColor: theme.colors.primarySoft,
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
    paddingVertical: theme.spacing.md,
    paddingHorizontal: theme.spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  label: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
  },
  value: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '600',
    maxWidth: '60%',
    textAlign: 'right',
  },
});
