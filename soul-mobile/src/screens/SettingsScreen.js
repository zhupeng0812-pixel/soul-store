import React from 'react';
import {
  View,
  Text,
  ScrollView,
  TouchableOpacity,
  StyleSheet,
  Alert,
} from 'react-native';
import Toast from 'react-native-toast-message';
import { useAuth } from '../contexts/AuthContext';
import { useTheme } from '../contexts/ThemeContext';
import { APP_CONFIG } from '../constants/config';

// 设置项组件
function SettingItem({ icon, title, subtitle, onPress, theme, isDanger }) {
  const styles = createItemStyles(theme);
  
  return (
    <TouchableOpacity 
      style={styles.container} 
      onPress={onPress}
      activeOpacity={0.7}
    >
      <Text style={styles.icon}>{icon}</Text>
      <View style={styles.content}>
        <Text style={[styles.title, isDanger && styles.dangerTitle]}>
          {title}
        </Text>
        {subtitle && (
          <Text style={styles.subtitle}>{subtitle}</Text>
        )}
      </View>
      <Text style={styles.arrow}>›</Text>
    </TouchableOpacity>
  );
}

// 分节标题组件
function SectionTitle({ title, theme }) {
  const styles = createSectionStyles(theme);
  return (
    <Text style={styles.title}>{title}</Text>
  );
}

// 用户信息卡片
function UserCard({ user, theme }) {
  const styles = createUserCardStyles(theme);
  
  return (
    <View style={styles.container}>
      <View style={styles.avatar}>
        <Text style={styles.avatarText}>
          {user?.display_name?.[0] || user?.username?.[0] || '?'}
        </Text>
      </View>
      <View style={styles.info}>
        <Text style={styles.name}>{user?.display_name || user?.username || '未知用户'}</Text>
        <Text style={styles.email}>{user?.email || user?.username || ''}</Text>
      </View>
    </View>
  );
}

export default function SettingsScreen() {
  const { theme, isDark, setTheme } = useTheme();
  const { user, logout } = useAuth();
  const styles = createStyles(theme);

  // 切换主题
  const handleToggleTheme = () => {
    const newTheme = isDark ? 'light' : 'dark';
    setTheme(newTheme);
    Toast.show({
      type: 'success',
      text1: '主题已切换',
      text2: newTheme === 'dark' ? '深色模式' : '浅色模式',
    });
  };

  // 处理退出登录
  const handleLogout = () => {
    Alert.alert(
      '确认退出',
      '确定要退出登录吗？',
      [
        { text: '取消', style: 'cancel' },
        { 
          text: '退出', 
          style: 'destructive',
          onPress: async () => {
            await logout();
            Toast.show({
              type: 'success',
              text1: '已退出登录',
            });
          }
        },
      ]
    );
  };

  // 显示关于信息
  const handleAbout = () => {
    Alert.alert(
      '关于',
      `${APP_CONFIG.name} v${APP_CONFIG.version}\n\nAI 灵魂管理平台\n\n基于 SoulStore Core API`,
      [{ text: '确定' }]
    );
  };

  return (
    <ScrollView style={styles.container}>
      {/* 用户信息 */}
      <UserCard user={user} theme={theme} />
      
      {/* 外观设置 */}
      <SectionTitle title="外观" theme={theme} />
      <SettingItem
        icon={isDark ? '🌙' : '☀️'}
        title="主题模式"
        subtitle={isDark ? '深色模式' : '浅色模式'}
        onPress={handleToggleTheme}
        theme={theme}
      />
      
      {/* 账户设置 */}
      <SectionTitle title="账户" theme={theme} />
      <SettingItem
        icon="👤"
        title="用户名"
        subtitle={user?.username || ''}
        onPress={() => {}}
        theme={theme}
      />
      <SettingItem
        icon="🏢"
        title="组织"
        subtitle={user?.org_id ? '已加入组织' : '未加入组织'}
        onPress={() => {}}
        theme={theme}
      />
      
      {/* 关于 */}
      <SectionTitle title="关于" theme={theme} />
      <SettingItem
        icon="ℹ️"
        title="关于 SoulStore"
        subtitle={`版本 ${APP_CONFIG.version}`}
        onPress={handleAbout}
        theme={theme}
      />
      
      {/* 退出登录 */}
      <View style={styles.logoutContainer}>
        <TouchableOpacity 
          style={styles.logoutButton}
          onPress={handleLogout}
        >
          <Text style={styles.logoutText}>退出登录</Text>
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
  logoutContainer: {
    padding: theme.spacing.lg,
    marginTop: theme.spacing.md,
  },
  logoutButton: {
    backgroundColor: `${theme.colors.error}20`,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    alignItems: 'center',
  },
  logoutText: {
    color: theme.colors.error,
    fontSize: theme.typography.body.fontSize,
    fontWeight: '600',
  },
});

const createItemStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: theme.spacing.md,
    backgroundColor: theme.colors.background,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  icon: {
    fontSize: 24,
    marginRight: theme.spacing.md,
    width: 32,
    textAlign: 'center',
  },
  content: {
    flex: 1,
  },
  title: {
    ...theme.typography.body,
    color: theme.colors.text,
  },
  dangerTitle: {
    color: theme.colors.error,
  },
  subtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  arrow: {
    fontSize: 20,
    color: theme.colors.textTertiary,
  },
});

const createSectionStyles = (theme) => StyleSheet.create({
  title: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    fontWeight: '600',
    paddingHorizontal: theme.spacing.md,
    paddingTop: theme.spacing.lg,
    paddingBottom: theme.spacing.sm,
    textTransform: 'uppercase',
  },
});

const createUserCardStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: theme.spacing.lg,
    backgroundColor: theme.colors.background,
    marginBottom: theme.spacing.md,
  },
  avatar: {
    width: 60,
    height: 60,
    borderRadius: 30,
    backgroundColor: theme.colors.primary,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: theme.spacing.md,
  },
  avatarText: {
    fontSize: 24,
    color: '#fff',
    fontWeight: 'bold',
  },
  info: {
    flex: 1,
  },
  name: {
    ...theme.typography.h3,
    color: theme.colors.text,
    marginBottom: 2,
  },
  email: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
  },
});
