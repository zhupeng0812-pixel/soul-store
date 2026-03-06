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
import Toast from 'react-native-toast-message';
import { listOpenClawInstances } from '../api/shells';
import { useTheme } from '../contexts/ThemeContext';
import {
  canAccessShellFiles,
  compareShellsByAvailability,
  getShellAvailability,
} from '../utils/shellAvailability';

// OpenClaw 实例卡片组件
function InstanceCard({ instance, onPress, theme }) {
  const styles = createCardStyles(theme);
  const availability = getShellAvailability({ shell_type: 'openclaw', ...instance });
  
  return (
    <TouchableOpacity style={styles.card} onPress={onPress} activeOpacity={0.7}>
      <View style={styles.header}>
        <Text style={styles.icon}>🌀</Text>
        <View style={styles.info}>
          <Text style={styles.name} numberOfLines={1}>
            {instance.name}
          </Text>
          <Text style={styles.model}>
            {instance.model_provider} / {instance.model_name}
          </Text>
        </View>
      </View>
      
      <View style={styles.footer}>
        <View style={[styles.statusBadge, { backgroundColor: `${availability.color}20` }]}>
          <View style={[styles.statusDot, { backgroundColor: availability.color }]} />
          <Text style={[styles.statusText, { color: availability.color }]}>
            {availability.label}
          </Text>
        </View>
        
        {instance.bridge_connected && (
          <View style={styles.bridgeBadge}>
            <Text style={styles.bridgeText}>Bridge ✓</Text>
          </View>
        )}
      </View>
    </TouchableOpacity>
  );
}

export default function FilesScreen() {
  const { theme } = useTheme();
  const navigation = useNavigation();
  
  const [instances, setInstances] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);

  // 加载 OpenClaw 实例
  const loadInstances = useCallback(async (showLoading = false) => {
    if (showLoading) setIsLoading(true);
    
    try {
      const data = await listOpenClawInstances();
      const normalizedInstances = data.map((inst) => ({
        shell_type: 'openclaw',
        ...inst,
      }));
      const activeInstances = normalizedInstances
        .filter((inst) => canAccessShellFiles(inst))
        .sort(compareShellsByAvailability);
      setInstances(activeInstances);
    } catch (error) {
      console.log('Load instances error:', error);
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

  // 首次加载
  useEffect(() => {
    loadInstances(true);
  }, [loadInstances]);

  // 页面聚焦时刷新
  useFocusEffect(
    useCallback(() => {
      loadInstances();
    }, [loadInstances])
  );

  // 下拉刷新
  const handleRefresh = () => {
    setIsRefreshing(true);
    loadInstances();
  };

  // 点击实例进入文件浏览器
  const handleInstancePress = (instance) => {
    navigation.navigate('FileBrowser', {
      shellId: instance.id,
      shellName: instance.name,
    });
  };

  const styles = createStyles(theme);

  // 渲染说明文本
  const renderHeader = () => (
    <View style={styles.headerInfo}>
      <Text style={styles.headerIcon}>📂</Text>
      <Text style={styles.headerTitle}>文件管理</Text>
      <Text style={styles.headerSubtitle}>
        选择一个 OpenClaw 实例来浏览和管理文件
      </Text>
    </View>
  );

  // 渲染空状态
  const renderEmpty = () => (
    <View style={styles.emptyContainer}>
      <Text style={styles.emptyIcon}>🌀</Text>
      <Text style={styles.emptyTitle}>暂无可用实例</Text>
      <Text style={styles.emptySubtitle}>
        没有可访问文件的 OpenClaw 实例
      </Text>
    </View>
  );

  // 渲染加载状态
  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color={theme.colors.primary} />
        <Text style={styles.loadingText}>加载中...</Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      <FlatList
        data={instances}
        keyExtractor={(item) => item.id}
        renderItem={({ item }) => (
          <InstanceCard
            instance={item}
            theme={theme}
            onPress={() => handleInstancePress(item)}
          />
        )}
        contentContainerStyle={styles.listContent}
        refreshControl={
          <RefreshControl
            refreshing={isRefreshing}
            onRefresh={handleRefresh}
            colors={[theme.colors.primary]}
          />
        }
        ListHeaderComponent={renderHeader}
        ListEmptyComponent={renderEmpty}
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
    marginTop: theme.spacing.md,
    color: theme.colors.textSecondary,
  },
  listContent: {
    padding: theme.spacing.md,
  },
  headerInfo: {
    alignItems: 'center',
    paddingVertical: theme.spacing.lg,
    marginBottom: theme.spacing.md,
  },
  headerIcon: {
    fontSize: 48,
    marginBottom: theme.spacing.sm,
  },
  headerTitle: {
    ...theme.typography.h2,
    color: theme.colors.text,
    marginBottom: theme.spacing.xs,
  },
  headerSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    textAlign: 'center',
  },
  emptyContainer: {
    alignItems: 'center',
    paddingVertical: theme.spacing.xl * 2,
  },
  emptyIcon: {
    fontSize: 60,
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
  },
});

const createCardStyles = (theme) => StyleSheet.create({
  card: {
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.lg,
    padding: theme.spacing.md,
    marginBottom: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: theme.spacing.md,
  },
  icon: {
    fontSize: 32,
    marginRight: theme.spacing.md,
  },
  info: {
    flex: 1,
  },
  name: {
    ...theme.typography.body,
    fontWeight: '600',
    color: theme.colors.text,
    marginBottom: 2,
  },
  model: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
  },
  footer: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  statusBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.xs,
    borderRadius: theme.borderRadius.sm,
    marginRight: theme.spacing.sm,
  },
  statusDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
    marginRight: 4,
  },
  statusText: {
    ...theme.typography.caption,
    fontWeight: '500',
  },
  bridgeBadge: {
    backgroundColor: `${theme.colors.success}20`,
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 2,
    borderRadius: theme.borderRadius.sm,
  },
  bridgeText: {
    ...theme.typography.caption,
    color: theme.colors.success,
  },
});
