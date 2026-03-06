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

// OpenClaw 实例卡片组件
function InstanceCard({ instance, onPress, theme }) {
  const styles = createCardStyles(theme);
  
  // 部署状态颜色
  const statusColors = {
    pending: '#f59e0b',
    configuring: '#3b82f6',
    deployed: '#10b981',
    failed: '#ef4444',
    stopped: '#6b7280',
  };
  
  const statusText = {
    pending: '待部署',
    configuring: '配置中',
    deployed: '运行中',
    failed: '部署失败',
    stopped: '已停止',
  };
  
  const statusColor = statusColors[instance.deploy_status] || theme.colors.textSecondary;
  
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
        <View style={[styles.statusBadge, { backgroundColor: `${statusColor}20` }]}>
          <View style={[styles.statusDot, { backgroundColor: statusColor }]} />
          <Text style={[styles.statusText, { color: statusColor }]}>
            {statusText[instance.deploy_status] || instance.deploy_status}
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
      // 只显示已部署或运行中的实例
      const activeInstances = data.filter(
        inst => inst.deploy_status === 'deployed' || inst.deploy_status === 'configuring'
      );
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
  }, []);

  // 页面聚焦时刷新
  useFocusEffect(
    useCallback(() => {
      loadInstances();
    }, [])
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
        没有运行中的 OpenClaw 实例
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
