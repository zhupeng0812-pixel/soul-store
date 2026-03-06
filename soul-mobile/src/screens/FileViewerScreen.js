import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  ScrollView,
  StyleSheet,
  ActivityIndicator,
  TouchableOpacity,
  TextInput,
  Alert,
  Platform,
} from 'react-native';
import { useRoute } from '@react-navigation/native';
import Markdown from 'react-native-markdown-display';
import Toast from 'react-native-toast-message';
import { getShellFile, putShellFile } from '../api/files';
import { useTheme } from '../contexts/ThemeContext';

// 判断文件是否为文本文件
function isTextFile(filename) {
  if (typeof filename !== 'string' || !filename.trim()) {
    return false;
  }
  const textExts = [
    'txt', 'md', 'json', 'yaml', 'yml', 'xml', 'csv',
    'js', 'ts', 'jsx', 'tsx', 'py', 'java', 'go', 'rs', 'c', 'cpp', 'h', 'hpp',
    'html', 'css', 'scss', 'sass', 'less',
    'sh', 'bash', 'zsh', 'fish',
    'dockerfile', 'makefile', 'cmake',
    'log', 'conf', 'config', 'ini', 'env',
  ];
  const ext = filename.split('.').pop()?.toLowerCase();
  return textExts.includes(ext);
}

// 判断文件是否为 Markdown
function isMarkdownFile(filename) {
  return typeof filename === 'string' && filename.toLowerCase().endsWith('.md');
}

// 判断文件是否为代码文件
function isCodeFile(filename) {
  if (typeof filename !== 'string' || !filename.trim()) {
    return false;
  }
  const codeExts = [
    'js', 'ts', 'jsx', 'tsx', 'py', 'java', 'go', 'rs', 'c', 'cpp', 'h', 'hpp',
    'html', 'css', 'scss', 'sass', 'less',
    'sh', 'bash', 'zsh', 'fish',
  ];
  const ext = filename.split('.').pop()?.toLowerCase();
  return codeExts.includes(ext);
}

export default function FileViewerScreen() {
  const { theme } = useTheme();
  const route = useRoute();
  const { shellId, filePath, fileName, fileSize } = route.params || {};
  const resolvedFileName = typeof fileName === 'string' && fileName.trim()
    ? fileName
    : (typeof filePath === 'string' && filePath.trim() ? filePath.split('/').pop() || filePath : '');
  const displayFileName = resolvedFileName || '未命名文件';
  
  const [content, setContent] = useState('');
  const [isLoading, setIsLoading] = useState(true);
  const [isEditing, setIsEditing] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState(null);
  const [isText, setIsText] = useState(true);

  // 加载文件内容
  useEffect(() => {
    loadFile();
  }, []);

  const loadFile = async () => {
    setIsLoading(true);
    setError(null);
    
    try {
      if (!shellId || !filePath) {
        throw new Error('文件参数缺失');
      }

      // 检查文件类型
      const canEdit = isTextFile(resolvedFileName);
      setIsText(canEdit);
      
      if (!canEdit) {
        setIsLoading(false);
        return;
      }
      
      // 获取文件内容
      const data = await getShellFile(shellId, filePath);
      
      if (typeof data === 'string') {
        setContent(data);
      } else if (data.content) {
        setContent(data.content);
      } else {
        setContent(JSON.stringify(data, null, 2));
      }
    } catch (err) {
      console.log('Load file error:', err);
      setError(err.message || '加载文件失败');
      Toast.show({
        type: 'error',
        text1: '加载失败',
        text2: err.message || '无法读取文件内容',
      });
    } finally {
      setIsLoading(false);
    }
  };

  // 保存文件
  const handleSave = async () => {
    setIsSaving(true);
    
    try {
      if (!shellId || !filePath) {
        throw new Error('文件参数缺失');
      }
      await putShellFile(shellId, filePath, content);
      Toast.show({
        type: 'success',
        text1: '保存成功',
      });
      setIsEditing(false);
    } catch (err) {
      Toast.show({
        type: 'error',
        text1: '保存失败',
        text2: err.message,
      });
    } finally {
      setIsSaving(false);
    }
  };

  // 放弃编辑
  const handleCancel = () => {
    Alert.alert(
      '确认放弃',
      '确定要放弃未保存的修改吗？',
      [
        { text: '取消', style: 'cancel' },
        { 
          text: '放弃', 
          style: 'destructive',
          onPress: () => {
            setIsEditing(false);
            loadFile(); // 重新加载原内容
          }
        },
      ]
    );
  };

  const styles = createStyles(theme);

  // 渲染加载状态
  if (isLoading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color={theme.colors.primary} />
        <Text style={styles.loadingText}>加载中...</Text>
      </View>
    );
  }

  // 渲染错误状态
  if (error) {
    return (
      <View style={styles.errorContainer}>
        <Text style={styles.errorText}>{error}</Text>
        <TouchableOpacity style={styles.retryButton} onPress={loadFile}>
          <Text style={styles.retryButtonText}>重试</Text>
        </TouchableOpacity>
      </View>
    );
  }

  // 渲染二进制文件提示
  if (!isText) {
    return (
      <View style={styles.binaryContainer}>
        <Text style={styles.binaryIcon}>📎</Text>
        <Text style={styles.binaryTitle}>二进制文件</Text>
        <Text style={styles.binarySubtitle}>
          {displayFileName}
        </Text>
        <Text style={styles.binarySize}>
          大小: {fileSize ? (fileSize / 1024).toFixed(2) + ' KB' : '未知'}
        </Text>
      </View>
    );
  }

  return (
    <View style={styles.container}>
      {/* 工具栏 */}
      <View style={styles.toolbar}>
        {isEditing ? (
          <>
            <TouchableOpacity 
              style={[styles.toolbarButton, styles.cancelButton]} 
              onPress={handleCancel}
            >
              <Text style={styles.toolbarButtonText}>取消</Text>
            </TouchableOpacity>
            <TouchableOpacity 
              style={[styles.toolbarButton, styles.saveButton]} 
              onPress={handleSave}
              disabled={isSaving}
            >
              {isSaving ? (
                <ActivityIndicator size="small" color="#fff" />
              ) : (
                <Text style={[styles.toolbarButtonText, styles.saveButtonText]}>
                  保存
                </Text>
              )}
            </TouchableOpacity>
          </>
        ) : (
          <TouchableOpacity 
            style={styles.toolbarButton}
            onPress={() => setIsEditing(true)}
          >
            <Text style={styles.toolbarButtonText}>编辑</Text>
          </TouchableOpacity>
        )}
      </View>

      {/* 文件内容 */}
      {isEditing ? (
        <TextInput
          style={styles.editor}
          value={content}
          onChangeText={setContent}
          multiline
          textAlignVertical="top"
          autoCapitalize="none"
          autoCorrect={false}
        />
      ) : (
        <ScrollView style={styles.content}>
          {isMarkdownFile(resolvedFileName) ? (
            <Markdown
              style={markdownStyles(theme)}
            >
              {content}
            </Markdown>
          ) : (
            <Text style={styles.plainText}>{content}</Text>
          )}
        </ScrollView>
      )}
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
    backgroundColor: theme.colors.background,
  },
  loadingText: {
    marginTop: theme.spacing.md,
    color: theme.colors.textSecondary,
  },
  errorContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: theme.spacing.lg,
    backgroundColor: theme.colors.background,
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
  binaryContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: theme.spacing.lg,
    backgroundColor: theme.colors.background,
  },
  binaryIcon: {
    fontSize: 80,
    marginBottom: theme.spacing.lg,
  },
  binaryTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
    marginBottom: theme.spacing.md,
  },
  binarySubtitle: {
    ...theme.typography.body,
    color: theme.colors.textSecondary,
    marginBottom: theme.spacing.sm,
  },
  binarySize: {
    ...theme.typography.bodySmall,
    color: theme.colors.textTertiary,
  },
  toolbar: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    padding: theme.spacing.md,
    backgroundColor: theme.colors.surface,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  toolbarButton: {
    backgroundColor: theme.colors.surfaceVariant,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.md,
    marginLeft: theme.spacing.sm,
    minWidth: 60,
    alignItems: 'center',
  },
  cancelButton: {
    backgroundColor: theme.colors.border,
  },
  saveButton: {
    backgroundColor: theme.colors.primary,
  },
  toolbarButtonText: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '600',
  },
  saveButtonText: {
    color: '#fff',
  },
  content: {
    flex: 1,
    padding: theme.spacing.md,
  },
  editor: {
    flex: 1,
    padding: theme.spacing.md,
    fontSize: theme.typography.body.fontSize,
    color: theme.colors.text,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
    textAlignVertical: 'top',
  },
  plainText: {
    fontSize: theme.typography.body.fontSize,
    color: theme.colors.text,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
    lineHeight: 24,
  },
});

const markdownStyles = (theme) => ({
  body: {
    color: theme.colors.text,
    fontSize: theme.typography.body.fontSize,
    lineHeight: 24,
  },
  heading1: {
    fontSize: 28,
    fontWeight: 'bold',
    marginVertical: theme.spacing.md,
    color: theme.colors.text,
  },
  heading2: {
    fontSize: 24,
    fontWeight: 'bold',
    marginVertical: theme.spacing.md,
    color: theme.colors.text,
  },
  heading3: {
    fontSize: 20,
    fontWeight: 'bold',
    marginVertical: theme.spacing.sm,
    color: theme.colors.text,
  },
  heading4: {
    fontSize: 18,
    fontWeight: 'bold',
    marginVertical: theme.spacing.sm,
    color: theme.colors.text,
  },
  heading5: {
    fontSize: 16,
    fontWeight: 'bold',
    marginVertical: theme.spacing.sm,
    color: theme.colors.text,
  },
  heading6: {
    fontSize: 14,
    fontWeight: 'bold',
    marginVertical: theme.spacing.sm,
    color: theme.colors.text,
  },
  paragraph: {
    marginVertical: theme.spacing.sm,
    lineHeight: 24,
  },
  code_inline: {
    backgroundColor: theme.colors.surfaceVariant,
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: theme.borderRadius.xs,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
    fontSize: 14,
  },
  code_block: {
    backgroundColor: theme.colors.surfaceVariant,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    marginVertical: theme.spacing.sm,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
  },
  fence: {
    backgroundColor: theme.colors.surfaceVariant,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    marginVertical: theme.spacing.sm,
  },
  blockquote: {
    borderLeftWidth: 4,
    borderLeftColor: theme.colors.primary,
    paddingLeft: theme.spacing.md,
    marginVertical: theme.spacing.sm,
    fontStyle: 'italic',
  },
  bullet_list: {
    marginLeft: theme.spacing.lg,
    marginVertical: theme.spacing.sm,
  },
  ordered_list: {
    marginLeft: theme.spacing.lg,
    marginVertical: theme.spacing.sm,
  },
  list_item: {
    marginVertical: theme.spacing.xs,
  },
  link: {
    color: theme.colors.primary,
  },
  table: {
    borderWidth: 1,
    borderColor: theme.colors.border,
    marginVertical: theme.spacing.sm,
  },
  thead: {
    backgroundColor: theme.colors.surfaceVariant,
  },
  th: {
    padding: theme.spacing.sm,
    fontWeight: 'bold',
  },
  td: {
    padding: theme.spacing.sm,
    borderTopWidth: 1,
    borderTopColor: theme.colors.border,
  },
});
