import React, { useState, useEffect, useCallback } from 'react';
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
import { SafeAreaView } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';
import * as DocumentPicker from 'expo-document-picker';
import * as ImagePicker from 'expo-image-picker';
import { listShellFiles, deleteShellFile, uploadShellFile } from '../api/files';
import { useTheme } from '../contexts/ThemeContext';
import { IconButton } from '../components/ui/Actions';
import { SurfaceCard } from '../components/ui/Cards';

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

function sanitizeUploadName(filename = '') {
  const trimmed = String(filename || '').trim();
  if (!trimmed) {
    return `file-${Date.now()}`;
  }

  return trimmed
    .replace(/[\\/]+/g, '-')
    .replace(/\s+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
    || `file-${Date.now()}`;
}

function buildUploadPath(currentPath, filename) {
  const safeName = sanitizeUploadName(filename);
  return currentPath ? `${currentPath}/${safeName}` : safeName;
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
  const [isUploading, setIsUploading] = useState(false);
  const [error, setError] = useState(null);

  // 加载文件列表
  const loadFiles = useCallback(async (path = '', options = {}) => {
    const { showLoading = true } = options;
    if (showLoading) {
      setIsLoading(true);
    }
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
      if (showLoading) {
        setIsLoading(false);
      }
    }
  }, [shellId]);

  // 首次加载
  useEffect(() => {
    void loadFiles('');
  }, [loadFiles, shellId]);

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
              loadFiles(currentPath);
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

  const uploadCandidates = useCallback(async (items) => {
    if (!items.length) {
      return;
    }

    setIsUploading(true);
    let successCount = 0;

    try {
      for (const item of items) {
        try {
          const targetPath = buildUploadPath(currentPath, item.name);
          await uploadShellFile(shellId, targetPath, item.sourceUri, {
            contentType: item.mimeType || 'application/octet-stream',
          });
          successCount += 1;
        } catch (err) {
          Toast.show({
            type: 'error',
            text1: '上传失败',
            text2: `${item.name || '文件'} 上传失败`,
          });
        }
      }

      if (successCount > 0) {
        Toast.show({
          type: 'success',
          text1: `已上传 ${successCount} 个文件`,
        });
        await loadFiles(currentPath);
      }
    } finally {
      setIsUploading(false);
    }
  }, [currentPath, loadFiles, shellId]);

  const handlePickImages = useCallback(async () => {
    try {
      const permission = await ImagePicker.requestMediaLibraryPermissionsAsync();
      if (!permission.granted) {
        Toast.show({
          type: 'info',
          text1: '需要相册权限',
          text2: '请先允许访问相册后再导入图片',
        });
        return;
      }

      const result = await ImagePicker.launchImageLibraryAsync({
        mediaTypes: ['images'],
        allowsMultipleSelection: true,
        quality: 1,
      });

      if (result.canceled) {
        return;
      }

      const imageItems = (result.assets || [])
        .filter((asset) => asset.uri)
        .map((asset) => ({
          sourceUri: asset.uri,
          name: asset.fileName || `image-${Date.now()}.jpg`,
          mimeType: asset.mimeType || asset.type || 'image/jpeg',
        }));

      await uploadCandidates(imageItems);
    } catch (err) {
      Toast.show({
        type: 'error',
        text1: '导入图片失败',
        text2: err.message || '请稍后重试',
      });
    }
  }, [uploadCandidates]);

  const handlePickDocuments = useCallback(async () => {
    try {
      const result = await DocumentPicker.getDocumentAsync({
        multiple: true,
        copyToCacheDirectory: true,
        type: '*/*',
      });

      if (result.canceled) {
        return;
      }

      const documentItems = (result.assets || []).map((asset) => ({
        sourceUri: asset.uri,
        name: asset.name || `file-${Date.now()}`,
        mimeType: asset.mimeType || 'application/octet-stream',
      }));

      await uploadCandidates(documentItems);
    } catch (err) {
      Toast.show({
        type: 'error',
        text1: '导入文件失败',
        text2: err.message || '请稍后重试',
      });
    }
  }, [uploadCandidates]);

  const handleCloseScreen = useCallback(() => {
    if (navigation.canGoBack()) {
      navigation.goBack();
      return;
    }

    navigation.navigate('Main');
  }, [navigation]);

  const styles = createStyles(theme);
  const pathParts = currentPath ? currentPath.split('/') : [];

  return (
    <View style={styles.container}>
      <SafeAreaView edges={['top']} style={styles.topBarSafeArea}>
        <View style={styles.topBar}>
          <IconButton
            icon="‹"
            onPress={handleCloseScreen}
            theme={theme}
            variant="ghost"
            style={styles.topBarButton}
            iconStyle={styles.topBarIcon}
          />
          <View style={styles.topBarCopy}>
            <Text style={styles.topBarTitle}>文件管理</Text>
            <Text style={styles.topBarSubtitle} numberOfLines={1}>
              {shellName || '实例文件'}
            </Text>
          </View>
          <View style={styles.topBarSpacer} />
        </View>
      </SafeAreaView>

      <SurfaceCard theme={theme} style={styles.headerCard} padding="md">
        <View style={styles.headerTop}>
          <View style={styles.headerIconWrap}>
            <Text style={styles.headerIcon}>📚</Text>
          </View>
          <View style={styles.headerCopy}>
            <Text style={styles.headerTitle} numberOfLines={1}>
              {shellName || '实例文件'}
            </Text>
            <Text style={styles.headerSubtitle}>
              {currentPath || '根目录'}
            </Text>
          </View>
        </View>

        <Breadcrumb
          paths={pathParts}
          onNavigate={navigateToPath}
          theme={theme}
        />

        <View style={styles.toolbar}>
          <TouchableOpacity
            style={styles.toolbarPrimaryButton}
            onPress={() => void handlePickImages()}
            disabled={isUploading}
          >
            <Text style={styles.toolbarPrimaryButtonText}>+ 图片</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.toolbarSecondaryButton}
            onPress={() => void handlePickDocuments()}
            disabled={isUploading}
          >
            <Text style={styles.toolbarSecondaryButtonText}>+ 文件</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.toolbarSecondaryButton}
            onPress={() => void loadFiles(currentPath)}
            disabled={isUploading}
          >
            <Text style={styles.toolbarSecondaryButtonText}>刷新</Text>
          </TouchableOpacity>
        </View>
      </SurfaceCard>

      {isUploading ? (
        <View style={styles.uploadingBar}>
          <ActivityIndicator size="small" color={theme.colors.primary} />
          <Text style={styles.uploadingText}>
            正在上传到 {currentPath || '根目录'}
          </Text>
        </View>
      ) : null}
      
      {/* 文件列表 */}
      {isLoading ? (
        <View style={styles.loadingContainer}>
          <ActivityIndicator size="large" color={theme.colors.primary} />
        </View>
      ) : error ? (
        <View style={styles.errorContainer}>
          <Text style={styles.errorText}>{error}</Text>
          <TouchableOpacity style={styles.retryButton} onPress={() => loadFiles(currentPath)}>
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
              <Text style={styles.emptyTitle}>当前目录为空</Text>
              <Text style={styles.emptyText}>可以直接上传图片或文件到这里</Text>
            </View>
          }
          showsVerticalScrollIndicator={false}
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
    backgroundColor: theme.colors.surface,
  },
  topBarSafeArea: {
    backgroundColor: theme.colors.surface,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
  },
  topBarButton: {
    width: 36,
    height: 36,
    borderWidth: 0,
  },
  topBarIcon: {
    fontSize: 28,
    lineHeight: 28,
    color: theme.colors.text,
    marginTop: -2,
  },
  topBarCopy: {
    flex: 1,
    minWidth: 0,
    paddingHorizontal: theme.spacing.sm,
  },
  topBarTitle: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
  },
  topBarSubtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  topBarSpacer: {
    width: 36,
    height: 36,
  },
  headerCard: {
    marginHorizontal: theme.spacing.md,
    marginTop: theme.spacing.md,
    marginBottom: theme.spacing.md,
  },
  headerTop: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: theme.spacing.md,
  },
  headerIconWrap: {
    width: 48,
    height: 48,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
    marginRight: theme.spacing.md,
  },
  headerIcon: {
    fontSize: 22,
  },
  headerCopy: {
    flex: 1,
    minWidth: 0,
  },
  headerTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  headerSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: 4,
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.lg,
  },
  toolbar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
    flexWrap: 'wrap',
  },
  toolbarPrimaryButton: {
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.md,
    backgroundColor: theme.colors.primary,
  },
  toolbarPrimaryButtonText: {
    ...theme.typography.bodySmall,
    color: '#fff',
    fontWeight: '700',
  },
  toolbarSecondaryButton: {
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.md,
    backgroundColor: theme.colors.surfaceVariant,
  },
  toolbarSecondaryButtonText: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  uploadingBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
    marginHorizontal: theme.spacing.md,
    marginBottom: theme.spacing.md,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.lg,
    backgroundColor: `${theme.colors.primary}10`,
    borderWidth: 1,
    borderColor: `${theme.colors.primary}20`,
  },
  uploadingText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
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
    paddingHorizontal: theme.spacing.md,
    paddingBottom: theme.spacing.xl * 2,
  },
  emptyContainer: {
    alignItems: 'center',
    paddingVertical: theme.spacing.xl * 2,
    paddingHorizontal: theme.spacing.lg,
    borderRadius: theme.borderRadius.xl,
    backgroundColor: theme.colors.background,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  emptyIcon: {
    fontSize: 52,
    marginBottom: theme.spacing.md,
  },
  emptyTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
    marginBottom: theme.spacing.xs,
  },
  emptyText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    textAlign: 'center',
    lineHeight: 20,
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
    borderRadius: theme.borderRadius.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
    marginBottom: theme.spacing.sm,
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
    flexWrap: 'wrap',
    marginBottom: theme.spacing.md,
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
