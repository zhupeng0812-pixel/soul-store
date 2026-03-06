import React, { useEffect, useState, useCallback } from 'react';
import {
  View,
  Text,
  SectionList,
  TouchableOpacity,
  StyleSheet,
  RefreshControl,
  ActivityIndicator,
} from 'react-native';
import { useNavigation, useFocusEffect } from '@react-navigation/native';
import Toast from 'react-native-toast-message';
import { listShells, listOpenClawInstances } from '../api/shells';
import { useTheme } from '../contexts/ThemeContext';
import {
  SHELL_GROUPS,
  compareShells,
  getShellAvailability,
  getShellGroup,
} from '../utils/shellAvailability';

// Shell 类型图标映射
const SHELL_TYPE_ICONS = {
  openclaw: '🌀',
  nanobot: '🤖',
  generic: '💻',
};

// 部署状态颜色
const DEPLOY_STATUS_COLORS = {
  pending: '#f59e0b',     // 橙色
  configuring: '#3b82f6', // 蓝色
  deployed: '#10b981',    // 绿色
  failed: '#ef4444',      // 红色
  stopped: '#6b7280',     // 灰色
};

// 部署状态文本
const DEPLOY_STATUS_TEXT = {
  pending: '待部署',
  configuring: '配置中',
  deployed: '运行中',
  failed: '部署失败',
  stopped: '已停止',
};

// Shell 卡片组件
function ShellCard({ shell, onPress, theme }) {
  const styles = createCardStyles(theme);
  
  const statusColor = DEPLOY_STATUS_COLORS[shell.deploy_status] || theme.colors.textSecondary;
  const statusText = DEPLOY_STATUS_TEXT[shell.deploy_status] || shell.deploy_status;
  const icon = SHELL_TYPE_ICONS[shell.shell_type] || '💻';
  
  const availability = getShellAvailability(shell);
  
  return (
    <TouchableOpacity style={styles.card} onPress={onPress} activeOpacity={0.7}>
      <View style={styles.header}>
        <View style={styles.iconContainer}>
          <Text style={styles.icon}>{icon}</Text>
        </View>
        <View style={styles.info}>
          <Text style={styles.name} numberOfLines={1}>
            {shell.name}
          </Text>
          <Text style={styles.type}>
            {shell.shell_type} · {shell.agent_type}
          </Text>
        </View>
        <View style={[styles.statusBadge, { backgroundColor: `${statusColor}20` }]}>
          <View style={[styles.statusDot, { backgroundColor: statusColor }]} />
          <Text style={[styles.statusText, { color: statusColor }]}>
            {statusText}
          </Text>
        </View>
      </View>
      
      <View style={styles.footer}>
        <View style={styles.healthIndicator}>
          <View style={[
            styles.healthDot,
            { backgroundColor: availability.color }
          ]} />
          <Text style={styles.healthText}>
            {availability.label}
          </Text>
        </View>
        
        {shell.bridge_connected && (
          <View style={styles.bridgeBadge}>
            <Text style={styles.bridgeText}>Bridge ✓</Text>
          </View>
        )}
        
        {shell.soul_id && (
          <View style={styles.soulBadge}>
            <Text style={styles.soulText}>已绑定灵魂</Text>
          </View>
        )}
      </View>
    </TouchableOpacity>
  );
}

export default function ShellsScreen() {
  const { theme } = useTheme();
  const navigation = useNavigation();
  
  const [shells, setShells] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);

  // 加载 Shells 数据
  const loadShells = useCallback(async (showLoading = false) => {
    if (showLoading) setIsLoading(true);
    
    try {
      // 获取基础 shells 列表
      const shellsData = await listShells();
      
      // 如果是 openclaw 类型，获取更详细的信息
      const openclawData = await listOpenClawInstances();
      
      // 合并数据
      const mergedData = shellsData.map(shell => {
        if (shell.shell_type === 'openclaw') {
          const openclawDetail = openclawData.find(
            o => o.id === shell.id
          );
          return { ...shell, ...openclawDetail };
        }
        return shell;
      });
      
      setShells(mergedData);
    } catch (error) {
      console.log('Load shells error:', error);
      Toast.show({
        type: 'error',
        text1: '加载失败',
        text2: error.message || '无法获取 Shells 列表',
      });
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  }, []);

  // 首次加载
  useEffect(() => {
    loadShells(true);
  }, []);

  // 页面聚焦时刷新
  useFocusEffect(
    useCallback(() => {
      loadShells();
    }, [])
  );

  // 下拉刷新
  const handleRefresh = () => {
    setIsRefreshing(true);
    loadShells();
  };

  // 点击 Shell 卡片
  const handleShellPress = (shell) => {
    if (shell.shell_type !== 'openclaw') {
      Toast.show({
        type: 'info',
        text1: '暂不支持聊天',
        text2: '移动端当前仅支持 OpenClaw 实例聊天',
      });
      return;
    }

    navigation.navigate('Chat', { 
      shellId: shell.id,
      shellName: shell.name,
      shellType: shell.shell_type,
    });
  };

  const styles = createStyles(theme);
  const sections = SHELL_GROUPS
    .map((group) => ({
      title: group.title,
      key: group.key,
      data: shells
        .filter((shell) => getShellGroup(shell) === group.key)
        .sort(compareShells),
    }))
    .filter((section) => section.data.length > 0);

  // 渲染空状态
  const renderEmpty = () => (
    <View style={styles.emptyContainer}>
      <Text style={styles.emptyIcon}>💻</Text>
      <Text style={styles.emptyTitle}>暂无 Shell</Text>
      <Text style={styles.emptySubtitle}>
        您还没有创建任何 Shell 实例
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
      <SectionList
        sections={sections}
        keyExtractor={(item) => item.id}
        renderItem={({ item }) => (
          <ShellCard
            shell={item}
            theme={theme}
            onPress={() => handleShellPress(item)}
          />
        )}
        renderSectionHeader={({ section }) => (
          <View style={styles.sectionHeader}>
            <Text style={styles.sectionTitle}>{section.title}</Text>
            <Text style={styles.sectionCount}>{section.data.length}</Text>
          </View>
        )}
        contentContainerStyle={styles.listContent}
        refreshControl={
          <RefreshControl
            refreshing={isRefreshing}
            onRefresh={handleRefresh}
            colors={[theme.colors.primary]}
          />
        }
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
    paddingBottom: theme.spacing.xl,
  },
  sectionHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingTop: theme.spacing.sm,
    paddingBottom: theme.spacing.sm,
  },
  sectionTitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    fontWeight: '700',
    textTransform: 'uppercase',
  },
  sectionCount: {
    ...theme.typography.caption,
    color: theme.colors.textTertiary,
  },
  emptyContainer: {
    flex: 1,
    justifyContent: 'center',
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
  iconContainer: {
    width: 44,
    height: 44,
    borderRadius: theme.borderRadius.md,
    backgroundColor: theme.colors.surfaceVariant,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: theme.spacing.md,
  },
  icon: {
    fontSize: 24,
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
  type: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    textTransform: 'uppercase',
  },
  statusBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.xs,
    borderRadius: theme.borderRadius.sm,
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
  footer: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  healthIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    marginRight: theme.spacing.md,
  },
  healthDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 4,
  },
  healthText: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
  },
  bridgeBadge: {
    backgroundColor: `${theme.colors.success}20`,
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 2,
    borderRadius: theme.borderRadius.sm,
    marginRight: theme.spacing.sm,
  },
  bridgeText: {
    ...theme.typography.caption,
    color: theme.colors.success,
  },
  soulBadge: {
    backgroundColor: `${theme.colors.secondary}20`,
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 2,
    borderRadius: theme.borderRadius.sm,
  },
  soulText: {
    ...theme.typography.caption,
    color: theme.colors.secondary,
  },
});
