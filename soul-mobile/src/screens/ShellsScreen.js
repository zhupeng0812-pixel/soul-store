import React, { useEffect, useState, useCallback } from 'react';
import {
  View,
  Text,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';
import { useNavigation, useFocusEffect } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';

import { listShells, listOpenClawInstances } from '../api/shells';
import { useTheme } from '../contexts/ThemeContext';

function getStatusInfo(shell) {
  if (shell.bridge_connected || shell.deploy_status === 'online') {
    return { label: '在线', color: '#10b981' };
  }
  if (shell.deploy_status === 'deployed') {
    return { label: '已部署', color: '#f59e0b' };
  }
  if (['configuring', 'deploying', 'pending'].includes(shell.deploy_status)) {
    return { label: '准备中', color: '#3b82f6' };
  }
  if (shell.deploy_status === 'failed') {
    return { label: '异常', color: '#ef4444' };
  }
  if (shell.deploy_status === 'stopped') {
    return { label: '已停止', color: '#6b7280' };
  }
  return { label: '未知', color: '#6b7280' };
}

function ShellCard({ shell, onPress, theme }) {
  const styles = createCardStyles(theme);
  const status = getStatusInfo(shell);

  return (
    <TouchableOpacity style={styles.card} onPress={onPress} activeOpacity={0.78}>
      <View style={styles.avatarWrap}>
        <Text style={styles.avatarText}>
          {(shell.name || '?')[0].toUpperCase()}
        </Text>
      </View>
      <View style={styles.content}>
        <Text style={styles.name} numberOfLines={1}>{shell.name}</Text>
        <Text style={styles.meta} numberOfLines={1}>
          {shell.agent_type || 'OpenClaw'}
        </Text>
      </View>
      <View style={styles.statusWrap}>
        <View style={[styles.statusDot, { backgroundColor: status.color }]} />
        <Text style={[styles.statusText, { color: status.color }]}>{status.label}</Text>
      </View>
      <Text style={styles.arrow}>›</Text>
    </TouchableOpacity>
  );
}

export default function ShellsScreen() {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();
  const navigation = useNavigation();

  const [shells, setShells] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const loadShells = useCallback(async (showLoading = false) => {
    if (showLoading) {
      setIsLoading(true);
    }

    try {
      const shellsData = await listShells();
      const openclawData = await listOpenClawInstances();

      const openclawShells = shellsData
        .filter((shell) => shell.shell_type === 'openclaw')
        .map((shell) => {
          const detail = openclawData.find((inst) => inst.id === shell.id);
          return { ...shell, ...detail };
        })
        .sort((a, b) => {
          const aOnline = a.bridge_connected || a.deploy_status === 'online';
          const bOnline = b.bridge_connected || b.deploy_status === 'online';
          if (aOnline !== bOnline) return bOnline ? 1 : -1;
          return (a.name || '').localeCompare(b.name || '', 'zh-Hans-CN');
        });

      setShells(openclawShells);
    } catch (error) {
      console.log('Load shells error:', error);
      Toast.show({
        type: 'error',
        text1: '加载失败',
        text2: error.message || '无法获取实例列表',
      });
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  }, []);

  useEffect(() => {
    loadShells(true);
  }, [loadShells]);

  useFocusEffect(
    useCallback(() => {
      loadShells();
    }, [loadShells])
  );

  const handleRefresh = () => {
    setIsRefreshing(true);
    loadShells();
  };

  const handleShellPress = (shell) => {
    navigation.navigate('Chat', {
      shellId: shell.id,
      shellName: shell.name,
      shellType: shell.shell_type,
    });
  };

  const styles = createStyles(theme);

  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color={theme.colors.primary} />
        <Text style={styles.loadingText}>加载中…</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <View style={[styles.header, { paddingTop: insets.top + theme.spacing.md }]}>
        <View>
          <Text style={styles.headerTitle}>聊天</Text>
          <Text style={styles.headerSubtitle}>
            {shells.length} 个实例
          </Text>
        </View>
        <TouchableOpacity 
          style={styles.settingsButton}
          onPress={() => navigation.navigate('Settings')}
          activeOpacity={0.7}
        >
          <Text style={styles.settingsIcon}>⚙️</Text>
        </TouchableOpacity>
      </View>

      <FlatList
        data={shells}
        keyExtractor={(item) => item.id}
        renderItem={({ item }) => (
          <ShellCard
            shell={item}
            theme={theme}
            onPress={() => handleShellPress(item)}
          />
        )}
        contentContainerStyle={[
          styles.listContent,
          {
            paddingTop: theme.spacing.md,
            paddingBottom: theme.spacing.xl * 2,
          },
        ]}
        refreshControl={
          <RefreshControl
            refreshing={isRefreshing}
            onRefresh={handleRefresh}
            colors={[theme.colors.primary]}
            tintColor={theme.colors.primary}
          />
        }
        ListEmptyComponent={
          <View style={styles.emptyCard}>
            <Text style={styles.emptyIcon}>💬</Text>
            <Text style={styles.emptyTitle}>暂无可用实例</Text>
            <Text style={styles.emptySubtitle}>
              请先在管理平台创建并部署 OpenClaw 实例
            </Text>
          </View>
        }
        showsVerticalScrollIndicator={false}
      />
    </View>
  );
}

const createStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.surface,
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: theme.colors.surface,
  },
  loadingText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.md,
  },
  listContent: {
    paddingHorizontal: theme.spacing.md,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.lg,
    paddingBottom: theme.spacing.md,
    backgroundColor: theme.colors.surface,
    zIndex: 10,
  },
  headerTitle: {
    ...theme.typography.h1,
    color: theme.colors.text,
  },
  headerSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
  },
  settingsButton: {
    width: 44,
    height: 44,
    justifyContent: 'center',
    alignItems: 'flex-end',
  },
  settingsIcon: {
    fontSize: 24,
  },
  emptyCard: {
    alignItems: 'center',
    paddingVertical: theme.spacing.xl * 2,
    paddingHorizontal: theme.spacing.lg,
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.xl,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  emptyIcon: {
    fontSize: 48,
    marginBottom: theme.spacing.md,
  },
  emptyTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
    marginBottom: theme.spacing.xs,
  },
  emptySubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    textAlign: 'center',
    lineHeight: 20,
  },
});

const createCardStyles = (theme) => StyleSheet.create({
  card: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.lg,
    padding: theme.spacing.md,
    marginBottom: theme.spacing.sm,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  avatarWrap: {
    width: 44,
    height: 44,
    borderRadius: 14,
    backgroundColor: theme.colors.primarySoft,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: theme.spacing.md,
  },
  avatarText: {
    fontSize: 18,
    fontWeight: '700',
    color: theme.colors.primary,
  },
  content: {
    flex: 1,
    minWidth: 0,
  },
  name: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '600',
  },
  meta: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  statusWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    marginLeft: theme.spacing.sm,
  },
  statusDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    marginRight: 6,
  },
  statusText: {
    ...theme.typography.caption,
    fontWeight: '600',
  },
  arrow: {
    fontSize: 20,
    color: theme.colors.textTertiary,
    marginLeft: theme.spacing.sm,
  },
});
