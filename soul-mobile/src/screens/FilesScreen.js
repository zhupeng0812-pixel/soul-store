import React, { useEffect, useState, useCallback, useMemo } from 'react';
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

import { listOpenClawInstances } from '../api/shells';
import { useTheme } from '../contexts/ThemeContext';
import { FeedbackCard, MetricPill, SurfaceCard } from '../components/ui/Cards';
import { StatusBadge } from '../components/ui/Actions';
import {
  canAccessShellFiles,
  compareShellsByAvailability,
  getShellAvailability,
} from '../utils/shellAvailability';

function InstanceCard({ instance, onPress, theme }) {
  const styles = createCardStyles(theme);
  const availability = getShellAvailability({ shell_type: 'openclaw', ...instance });

  return (
    <TouchableOpacity style={styles.card} onPress={onPress} activeOpacity={0.82}>
      <View style={styles.header}>
        <View style={styles.iconWrap}>
          <Text style={styles.icon}>🗂️</Text>
        </View>
        <View style={styles.copy}>
          <Text style={styles.name} numberOfLines={1}>
            {instance.name}
          </Text>
          <Text style={styles.meta} numberOfLines={1}>
            {instance.model_provider || 'Provider 未知'} / {instance.model_name || 'Model 未知'}
          </Text>
        </View>
        <StatusBadge
          label={availability.label}
          theme={theme}
          color={availability.color}
          style={styles.statusBadge}
        />
      </View>

      <View style={styles.footer}>
        <Text style={styles.footerHint}>
          {instance.bridge_connected ? 'Bridge 已连接，可直接浏览文件' : 'Bridge 离线，但仍可通过中继访问'}
        </Text>
        <Text style={styles.footerAction}>进入目录 ›</Text>
      </View>
    </TouchableOpacity>
  );
}

export default function FilesScreen() {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();
  const navigation = useNavigation();

  const [instances, setInstances] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);

  const loadInstances = useCallback(async (showLoading = false) => {
    if (showLoading) {
      setIsLoading(true);
    }

    try {
      const data = await listOpenClawInstances();
      const normalizedInstances = data.map((instance) => ({
        shell_type: 'openclaw',
        ...instance,
      }));
      const activeInstances = normalizedInstances
        .filter((instance) => canAccessShellFiles(instance))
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

  useEffect(() => {
    loadInstances(true);
  }, [loadInstances]);

  useFocusEffect(
    useCallback(() => {
      loadInstances();
    }, [loadInstances])
  );

  const handleRefresh = () => {
    setIsRefreshing(true);
    loadInstances();
  };

  const handleInstancePress = (instance) => {
    navigation.navigate('FileBrowser', {
      shellId: instance.id,
      shellName: instance.name,
    });
  };

  const styles = createStyles(theme);
  const metrics = useMemo(() => {
    const connected = instances.filter((instance) => instance.bridge_connected).length;

    return {
      total: instances.length,
      connected,
      accessible: instances.length,
    };
  }, [instances]);

  const renderHeader = () => (
    <SurfaceCard theme={theme} style={styles.heroCard}>
      <View style={styles.heroTop}>
        <View style={styles.heroIconWrap}>
          <Text style={styles.heroIcon}>🧭</Text>
        </View>
        <View style={styles.heroCopy}>
          <Text style={styles.heroTitle}>文件工作区</Text>
          <Text style={styles.heroSubtitle}>
            在这里快速进入 OpenClaw 实例目录，查看、上传和管理会话相关文件。
          </Text>
        </View>
      </View>
      <View style={styles.metricRow}>
        <MetricPill label="可访问实例" value={String(metrics.accessible)} theme={theme} accentColor={theme.colors.primary} style={styles.metricPill} />
        <MetricPill label="Bridge 在线" value={String(metrics.connected)} theme={theme} accentColor={theme.colors.success} style={styles.metricPill} />
        <MetricPill label="全部目录" value={String(metrics.total)} theme={theme} />
      </View>
    </SurfaceCard>
  );

  const renderEmpty = () => (
    <SurfaceCard theme={theme} style={styles.emptyCard}>
      <Text style={styles.emptyIcon}>🗃️</Text>
      <Text style={styles.emptyTitle}>暂无可访问实例</Text>
      <Text style={styles.emptySubtitle}>
        只有可访问文件的 OpenClaw 实例会显示在这里，请先检查部署与 Bridge 状态。
      </Text>
    </SurfaceCard>
  );

  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <FeedbackCard theme={theme}>
          <ActivityIndicator size="large" color={theme.colors.primary} />
          <Text style={styles.loadingText}>正在同步文件实例…</Text>
        </FeedbackCard>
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
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
    marginRight: theme.spacing.md,
  },
  icon: {
    fontSize: 24,
  },
  copy: {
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
  },
  statusBadge: {
    marginLeft: theme.spacing.sm,
  },
  footer: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingTop: theme.spacing.sm,
    marginTop: theme.spacing.md,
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
});
