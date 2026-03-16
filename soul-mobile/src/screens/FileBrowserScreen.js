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
import { IconButton, PillButton } from '../components/ui/Actions';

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

export default function FileBrowserScreen() {
  const { theme } = useTheme();
  const route = useRoute();
  const navigation = useNavigation();
  const { shellId, shellName, initialPath = '' } = route.params || {};
  const currentPath = initialPath;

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
    void loadFiles(currentPath);
  }, [currentPath, loadFiles]);

  const pushFileBrowser = useCallback((path) => {
    const params = {
      shellId,
      shellName,
      initialPath: path,
    };

    if (typeof navigation.push === 'function') {
      navigation.push('FileBrowser', params);
      return;
    }

    navigation.navigate('FileBrowser', params);
  }, [navigation, shellId, shellName]);

  // 点击文件/文件夹
  const handleItemPress = (item) => {
    if (item.is_dir) {
      const newPath = currentPath 
        ? `${currentPath}/${item.name}` 
        : item.name;
      pushFileBrowser(newPath);
      return;
    }

    const filePath = currentPath 
      ? `${currentPath}/${item.name}` 
      : item.name;

    const params = {
      shellId,
      filePath,
      fileName: item.name,
      fileSize: item.size,
      returnTo: 'file_browser',
      browserPath: currentPath,
      browserShellName: shellName,
    };

    if (typeof navigation.push === 'function') {
      navigation.push('FileViewer', params);
      return;
    }

    navigation.navigate('FileViewer', params);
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

  const handlePickFiles = useCallback(() => {
    Alert.alert(
      '导入文件',
      '选择导入方式',
      [
        {
          text: '图片',
          onPress: () => {
            void handlePickImages();
          },
        },
        {
          text: '文件',
          onPress: () => {
            void handlePickDocuments();
          },
        },
        { text: '取消', style: 'cancel' },
      ]
    );
  }, [handlePickDocuments, handlePickImages]);

  const handleCloseScreen = useCallback(() => {
    if (navigation.canGoBack()) {
      navigation.goBack();
      return;
    }

    navigation.navigate('Main');
  }, [navigation]);

  const styles = createStyles(theme);
  const displayPath = currentPath || '根目录';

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
            <Text style={styles.topBarPath} numberOfLines={1}>
              {displayPath}
            </Text>
          </View>
          <View style={styles.topBarActions}>
            <PillButton
              label="+文件"
              onPress={handlePickFiles}
              disabled={isUploading}
              theme={theme}
              size="sm"
            />
            <PillButton
              label="刷新"
              onPress={() => void loadFiles(currentPath)}
              disabled={isUploading}
              theme={theme}
              variant="ghost"
              size="sm"
            />
          </View>
        </View>
      </SafeAreaView>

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
  topBarPath: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
  },
  topBarActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.xs,
    marginLeft: theme.spacing.sm,
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.lg,
  },
  uploadingBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
    marginHorizontal: theme.spacing.md,
    marginTop: theme.spacing.sm,
    marginBottom: theme.spacing.sm,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.xs + 2,
    borderRadius: theme.borderRadius.md,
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
    paddingHorizontal: theme.spacing.sm,
    paddingTop: theme.spacing.sm,
    paddingBottom: theme.spacing.xl,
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
});

const createItemStyles = (theme) => StyleSheet.create({
  container: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.sm + 2,
    paddingVertical: theme.spacing.sm,
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
    marginBottom: theme.spacing.xs,
  },
  icon: {
    fontSize: 20,
    marginRight: theme.spacing.sm,
    width: 24,
    textAlign: 'center',
  },
  info: {
    flex: 1,
  },
  name: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '600',
  },
  meta: {
    ...theme.typography.caption,
    color: theme.colors.textTertiary,
    marginTop: 1,
  },
  arrow: {
    fontSize: 18,
    color: theme.colors.textTertiary,
  },
});
