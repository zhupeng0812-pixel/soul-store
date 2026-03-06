import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  FlatList,
  TouchableOpacity,
  StyleSheet,
  Alert,
  ActivityIndicator,
} from 'react-native';
import { useRoute, useNavigation } from '@react-navigation/native';
import Toast from 'react-native-toast-message';
import { listShellFiles, deleteShellFile } from '../api/files';
import { useTheme } from '../contexts/ThemeContext';

// 文件类型图标
const FILE_ICONS = {
  folder: '📁',
  text: '📄',
  code: '💻',
  image: '🖼️',
  markdown: '📝',
  json: '📋',
  yaml: '⚙️',
  binary: '🔧',
  unknown: '📎',
};

// 根据文件扩展名获取图标
function getFileIcon(filename, isDir) {
  if (isDir) return FILE_ICONS.folder;
  
  const ext = filename.split('.').pop()?.toLowerCase();
  
  switch (ext) {
    case 'md':
      return FILE_ICONS.markdown;
    case 'txt':
      return FILE_ICONS.text;
    case 'json':
      return FILE_ICONS.json;
    case 'yaml':
    case 'yml':
      return FILE_ICONS.yaml;
    case 'js':
    case 'ts':
    case 'jsx':
    case 'tsx':
    case 'py':
    case 'java':
    case 'go':
    case 'rs':
      return FILE_ICONS.code;
    case 'png':
    case 'jpg':
    case 'jpeg':
    case 'gif':
    case 'svg':
      return FILE_ICONS.image;
    case 'exe':
    case 'bin':
    case 'so':
    case 'dll':
      return FILE_ICONS.binary;
    default:
      return FILE_ICONS.unknown;
  }
}

// 格式化文件大小
function formatFileSize(bytes) {
  if (bytes === undefined || bytes === null) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`;
}

// 文件项组件
function FileItem({ item, onPress, onLongPress, theme }) {
  const styles = createItemStyles(theme);
  const icon = getFileIcon(item.name, item.is_dir);
  
  return (
    <TouchableOpacity
      style={styles.container}
      onPress={() => onPress(item)}
      onLongPress={() => onLongPress(item)}
      delayLongPress={500}
    >
      <Text style={styles.icon}>{icon}</Text>
      <View style={styles.info}>
        <Text style={styles.name} numberOfLines={1}>
          {item.name}
        </Text>
        {!item.is_dir && (
          <Text style={styles.meta}>
            {formatFileSize(item.size)}
          </Text>
        )}
      </View>
      <Text style={styles.arrow}>›</Text>
    </TouchableOpacity>
  );
}

// 面包屑导航
function Breadcrumb({ paths, onNavigate, theme }) {
  const styles = createBreadcrumbStyles(theme);
  
  return (
    <View style={styles.container}>
      <TouchableOpacity onPress={() => onNavigate('')}>
        <Text style={styles.root}>根目录</Text>
      </TouchableOpacity>
      {paths.map((path, index) => (
        <View key={index} style={styles.item}>
          <Text style={styles.separator}>›</Text>
          <TouchableOpacity onPress={() => onNavigate(paths.slice(0, index + 1).join('/'))}>
            <Text style={index === paths.length - 1 ? styles.current : styles.path}>
              {path}
            </Text>
          </TouchableOpacity>
        </View>
      ))}
    </View>
  );
}

export default function FileBrowserScreen() {
  const { theme } = useTheme();
  const route = useRoute();
  const navigation = useNavigation();
  const { shellId, shellName } = route.params || {};
  
  const [currentPath, setCurrentPath] = useState('');
  const [files, setFiles] = useState([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  // 加载文件列表
  const loadFiles = async (path = currentPath) => {
    setIsLoading(true);
    setError(null);
    
    try {
      const data = await listShellFiles(shellId, path);
      
      // 分离文件夹和文件，文件夹排在前面
      const entries = data.entries || [];
      const sorted = entries.sort((a, b) => {
        if (a.is_dir === b.is_dir) {
          return a.name.localeCompare(b.name);
        }
        return a.is_dir ? -1 : 1;
      });
      
      setFiles(sorted);
    } catch (err) {
      console.log('Load files error:', err);
      setError(err.message || '加载文件列表失败');
      Toast.show({
        type: 'error',
        text1: '加载失败',
        text2: err.message || '无法获取文件列表',
      });
    } finally {
      setIsLoading(false);
    }
  };

  // 首次加载
  useEffect(() => {
    loadFiles();
  }, []);

  // 导航到某个路径
  const navigateToPath = (path) => {
    setCurrentPath(path);
    loadFiles(path);
  };

  // 点击文件/文件夹
  const handleItemPress = (item) => {
    if (item.is_dir) {
      // 进入文件夹
      const newPath = currentPath 
        ? `${currentPath}/${item.name}` 
        : item.name;
      navigateToPath(newPath);
    } else {
      // 打开文件
      const filePath = currentPath 
        ? `${currentPath}/${item.name}` 
        : item.name;
      
      navigation.navigate('FileViewer', {
        shellId,
        filePath,
        fileName: item.name,
        fileSize: item.size,
      });
    }
  };

  // 长按删除
  const handleItemLongPress = (item) => {
    Alert.alert(
      '确认删除',
      `确定要删除 "${item.name}" 吗？`,
      [
        { text: '取消', style: 'cancel' },
        { 
          text: '删除', 
          style: 'destructive',
          onPress: async () => {
            try {
              const filePath = currentPath 
                ? `${currentPath}/${item.name}` 
                : item.name;
              await deleteShellFile(shellId, filePath);
              Toast.show({
                type: 'success',
                text1: '删除成功',
              });
              loadFiles();
            } catch (err) {
              Toast.show({
                type: 'error',
                text1: '删除失败',
                text2: err.message,
              });
            }
          }
        },
      ]
    );
  };

  // 返回上一级
  const handleGoBack = () => {
    if (!currentPath) return;
    
    const parts = currentPath.split('/');
    parts.pop();
    const parentPath = parts.join('/');
    navigateToPath(parentPath);
  };

  const styles = createStyles(theme);
  const pathParts = currentPath ? currentPath.split('/') : [];

  return (
    <View style={styles.container}>
      {/* 面包屑导航 */}
      <Breadcrumb 
        paths={pathParts} 
        onNavigate={navigateToPath}
        theme={theme}
      />
      
      {/* 文件列表 */}
      {isLoading ? (
        <View style={styles.loadingContainer}>
          <ActivityIndicator size="large" color={theme.colors.primary} />
        </View>
      ) : error ? (
        <View style={styles.errorContainer}>
          <Text style={styles.errorText}>{error}</Text>
          <TouchableOpacity style={styles.retryButton} onPress={() => loadFiles()}>
            <Text style={styles.retryButtonText}>重试</Text>
          </TouchableOpacity>
        </View>
      ) : (
        <FlatList
          data={files}
          keyExtractor={(item) => item.path}
          renderItem={({ item }) => (
            <FileItem
              item={item}
              theme={theme}
              onPress={handleItemPress}
              onLongPress={handleItemLongPress}
            />
          )}
          contentContainerStyle={styles.listContent}
          ListEmptyComponent={
            <View style={styles.emptyContainer}>
              <Text style={styles.emptyIcon}>📂</Text>
              <Text style={styles.emptyText}>空文件夹</Text>
            </View>
          }
        />
      )}
      
      {/* 返回按钮（当不在根目录时显示） */}
      {currentPath ? (
        <TouchableOpacity style={styles.fab} onPress={handleGoBack}>
          <Text style={styles.fabText}>←</Text>
        </TouchableOpacity>
      ) : null}
    </View>
  );
}

const createStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.background,
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
  },
  errorContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: theme.spacing.lg,
  },
  errorText: {
    ...theme.typography.body,
    color: theme.colors.error,
    textAlign: 'center',
    marginBottom: theme.spacing.md,
  },
  retryButton: {
    backgroundColor: theme.colors.primary,
    paddingHorizontal: theme.spacing.lg,
    paddingVertical: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
  },
  retryButtonText: {
    color: '#fff',
    fontWeight: '600',
  },
  listContent: {
    flexGrow: 1,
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
  emptyText: {
    ...theme.typography.body,
    color: theme.colors.textSecondary,
  },
  fab: {
    position: 'absolute',
    right: theme.spacing.lg,
    bottom: theme.spacing.lg,
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: theme.colors.primary,
    justifyContent: 'center',
    alignItems: 'center',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.25,
    shadowRadius: 4,
    elevation: 5,
  },
  fabText: {
    color: '#fff',
    fontSize: 24,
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
  info: {
    flex: 1,
  },
  name: {
    ...theme.typography.body,
    color: theme.colors.text,
    marginBottom: 2,
  },
  meta: {
    ...theme.typography.caption,
    color: theme.colors.textTertiary,
  },
  arrow: {
    fontSize: 20,
    color: theme.colors.textTertiary,
  },
});

const createBreadcrumbStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: theme.spacing.md,
    backgroundColor: theme.colors.surface,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
    flexWrap: 'wrap',
  },
  root: {
    ...theme.typography.bodySmall,
    color: theme.colors.primary,
    fontWeight: '600',
  },
  item: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  separator: {
    ...theme.typography.bodySmall,
    color: theme.colors.textTertiary,
    marginHorizontal: theme.spacing.xs,
  },
  path: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
  },
  current: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '600',
  },
});
