import React, { useEffect, useState, useCallback, useMemo } from 'react';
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
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';

import { listShells, listOpenClawInstances } from '../api/shells';
import { useTheme } from '../contexts/ThemeContext';
import { FeedbackCard, MetricPill, SurfaceCard } from '../components/ui/Cards';
import { StatusBadge } from '../components/ui/Actions';
import {
  SHELL_GROUPS,
  compareShells,
  getShellAvailability,
  getShellGroup,
} from '../utils/shellAvailability';

const SHELL_TYPE_ICONS = {
  openclaw: '🌀',
  nanobot: '🤖',
  generic: '💻',
};

const DEPLOY_STATUS_COLORS = {
  pending: '#f59e0b',
  configuring: '#3b82f6',
  deployed: '#10b981',
  failed: '#ef4444',
  stopped: '#6b7280',
};

const DEPLOY_STATUS_TEXT = {
  pending: '待部署',
  configuring: '配置中',
  deployed: '运行中',
  failed: '部署失败',
  stopped: '已停止',
};

function ShellCard({ shell, onPress, theme }) {
  const styles = createCardStyles(theme);
  const statusColor = DEPLOY_STATUS_COLORS[shell.deploy_status] || theme.colors.textSecondary;
  const statusText = DEPLOY_STATUS_TEXT[shell.deploy_status] || shell.deploy_status || '状态未知';
  const icon = SHELL_TYPE_ICONS[shell.shell_type] || '💻';
  const availability = getShellAvailability(shell);
  const canChat = shell.shell_type === 'openclaw';

  return (
    <TouchableOpacity style={styles.card} onPress={onPress} activeOpacity={0.82}>
      <View style={styles.header}>
        <View style={styles.iconWrap}>
          <Text style={styles.icon}>{icon}</Text>
        </View>
        <View style={styles.info}>
          <Text style={styles.name} numberOfLines={1}>
            {shell.name}
          </Text>
          <Text style={styles.meta} numberOfLines={1}>
            {shell.shell_type} · {shell.agent_type || '未指定代理'}
          </Text>
        </View>
        <StatusBadge
          label={statusText}
          theme={theme}
          color={statusColor}
          style={styles.deployBadge}
        />
      </View>

      <View style={styles.statRow}>
        <StatusBadge
          label={availability.label}
          theme={theme}
          color={availability.color}
          style={styles.statChip}
        />
        {shell.bridge_connected ? (
          <StatusBadge
            label="Bridge 在线"
            theme={theme}
            color={theme.colors.success}
            showDot={false}
            style={styles.statChip}
          />
        ) : null}
        {shell.soul_id ? (
          <StatusBadge
            label="已绑定灵魂"
            theme={theme}
            showDot={false}
            style={styles.statChip}
          />
        ) : null}
      </View>

      <View style={styles.footer}>
        <Text style={styles.footerHint}>
          {canChat ? '点击进入聊天与文件上下文' : '当前移动端仅展示状态'}
        </Text>
        <Text style={[styles.footerAction, !canChat && styles.footerActionMuted]}>
          {canChat ? '进入会话 ›' : '暂不可聊'}
        </Text>
      </View>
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

      const mergedData = shellsData.map((shell) => {
        if (shell.shell_type === 'openclaw') {
          const openclawDetail = openclawData.find((instance) => instance.id === shell.id);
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
        text2: error.message || '无法获取 Shell 列表',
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
  const sections = useMemo(() => (
    SHELL_GROUPS
      .map((group) => ({
        title: group.title,
        key: group.key,
        data: shells
          .filter((shell) => getShellGroup(shell) === group.key)
          .sort(compareShells),
      }))
      .filter((section) => section.data.length > 0)
  ), [shells]);

  const shellMetrics = useMemo(() => {
    const online = shells.filter((shell) => getShellAvailability(shell).group === 'online').length;
    const openclaw = shells.filter((shell) => shell.shell_type === 'openclaw').length;

    return {
      total: shells.length,
      online,
      openclaw,
    };
  }, [shells]);

  const renderHeader = () => (
    <SurfaceCard theme={theme} style={styles.heroCard}>
      <View style={styles.heroTop}>
        <View style={styles.heroIconWrap}>
          <Text style={styles.heroIcon}>🛰️</Text>
        </View>
        <View style={styles.heroCopy}>
          <Text style={styles.heroTitle}>会话入口</Text>
          <Text style={styles.heroSubtitle}>
            选择一个可用实例进入移动端聊天，状态与排序会优先体现可连接性。
          </Text>
        </View>
      </View>
      <View style={styles.metricRow}>
        <MetricPill label="全部实例" value={String(shellMetrics.total)} theme={theme} style={styles.metricPill} />
        <MetricPill label="在线可聊" value={String(shellMetrics.online)} theme={theme} accentColor={theme.colors.success} style={styles.metricPill} />
        <MetricPill label="OpenClaw" value={String(shellMetrics.openclaw)} theme={theme} accentColor={theme.colors.primary} />
      </View>
    </SurfaceCard>
  );

  const renderEmpty = () => (
    <SurfaceCard theme={theme} style={styles.emptyCard}>
      <Text style={styles.emptyIcon}>🪐</Text>
      <Text style={styles.emptyTitle}>还没有可用实例</Text>
      <Text style={styles.emptySubtitle}>
        创建或部署一个 Shell 后，它会出现在这里并按可用状态分组。
      </Text>
    </SurfaceCard>
  );

  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <FeedbackCard theme={theme}>
          <ActivityIndicator size="large" color={theme.colors.primary} />
          <Text style={styles.loadingText}>正在同步实例列表…</Text>
        </FeedbackCard>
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
            <View style={styles.sectionCountBadge}>
              <Text style={styles.sectionCount}>{section.data.length}</Text>
            </View>
          </View>
        )}
        contentContainerStyle={[
          styles.listContent,
          {
            paddingTop: insets.top + theme.spacing.md,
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
        stickySectionHeadersEnabled={false}
        ListHeaderComponent={renderHeader}
        ListEmptyComponent={renderEmpty}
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
    padding: theme.spacing.lg,
  },
  loadingText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.md,
  },
  listContent: {
    paddingHorizontal: theme.spacing.md,
  },
  heroCard: {
    marginBottom: theme.spacing.lg,
  },
  heroTop: {
    flexDirection: 'row',
    alignItems: 'flex-start',
  },
  heroIconWrap: {
    width: 56,
    height: 56,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
    marginRight: theme.spacing.md,
  },
  heroIcon: {
    fontSize: 24,
  },
  heroCopy: {
    flex: 1,
  },
  heroTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  heroSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
    lineHeight: 20,
  },
  metricRow: {
    flexDirection: 'row',
    marginTop: theme.spacing.md,
  },
  metricPill: {
    marginRight: theme.spacing.sm,
  },
  sectionHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: theme.spacing.sm,
  },
  sectionTitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    fontWeight: '700',
    textTransform: 'uppercase',
  },
  sectionCountBadge: {
    minWidth: 28,
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 4,
    borderRadius: 999,
    alignItems: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  sectionCount: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    fontWeight: '700',
  },
  emptyCard: {
    alignItems: 'center',
  },
  emptyIcon: {
    fontSize: 56,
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
    lineHeight: 20,
    textAlign: 'center',
  },
});


const createCardStyles = (theme) => StyleSheet.create({
  card: {
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.xl,
    padding: theme.spacing.md,
    marginBottom: theme.spacing.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  iconWrap: {
    width: 48,
    height: 48,
    borderRadius: 16,
    backgroundColor: theme.colors.surfaceVariant,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: theme.spacing.md,
  },
  icon: {
    fontSize: 24,
  },
  info: {
    flex: 1,
    minWidth: 0,
  },
  name: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
  },
  meta: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 4,
    textTransform: 'uppercase',
  },
  deployBadge: {
    marginLeft: theme.spacing.sm,
  },
  statRow: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    marginTop: theme.spacing.md,
  },
  statChip: {
    marginRight: theme.spacing.sm,
    marginBottom: theme.spacing.sm,
  },
  footer: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingTop: theme.spacing.sm,
    borderTopWidth: 1,
    borderTopColor: theme.colors.border,
  },
  footerHint: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    flex: 1,
    paddingRight: theme.spacing.md,
  },
  footerAction: {
    ...theme.typography.bodySmall,
    color: theme.colors.primary,
    fontWeight: '700',
  },
  footerActionMuted: {
    color: theme.colors.textTertiary,
  },
});
