import React, { useState, useEffect, useCallback, useRef } from 'react';
import {
  View,
  Text,
  ScrollView,
  StyleSheet,
  ActivityIndicator,
  TextInput,
  Alert,
  Platform,
} from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import { SafeAreaView } from 'react-native-safe-area-context';
import Markdown from 'react-native-markdown-display';
import Toast from 'react-native-toast-message';
import { getShellFile, putShellFile } from '../api/files';
import { useTheme } from '../contexts/ThemeContext';
import { FeedbackCard } from '../components/ui/Cards';
import { IconButton, PillButton } from '../components/ui/Actions';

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

export default function FileViewerScreen() {
  const { theme } = useTheme();
  const navigation = useNavigation();
  const route = useRoute();
  const {
    shellId,
    filePath,
    fileName,
    fileSize,
    returnTo,
    browserPath = '',
    browserShellName = '',
  } = route.params || {};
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
  const isHandlingBrowserReturn = useRef(false);
  const formattedFileSize = fileSize ? `${(fileSize / 1024).toFixed(1)} KB` : '';
  const displayTitle = formattedFileSize
    ? `${displayFileName}（${formattedFileSize}）`
    : displayFileName;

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

  const returnToFileBrowser = useCallback(() => {
    if (isHandlingBrowserReturn.current) {
      return;
    }

    isHandlingBrowserReturn.current = true;

    const state = typeof navigation.getState === 'function' ? navigation.getState() : undefined;
    const routes = state?.routes || [];
    const browserIndex = routes.map((item) => item.name).lastIndexOf('FileBrowser');

    if (typeof navigation.reset === 'function') {
      if (browserIndex >= 0) {
        const browserRoutes = routes.slice(0, browserIndex + 1);
        navigation.reset({
          index: browserRoutes.length - 1,
          routes: browserRoutes,
        });
        return;
      }

      const nextRoutes = [
        ...routes.slice(0, Math.max(routes.length - 1, 0)),
        {
          name: 'FileBrowser',
          params: {
            shellId,
            shellName: browserShellName,
            initialPath: browserPath,
          },
        },
      ];

      navigation.reset({
        index: nextRoutes.length - 1,
        routes: nextRoutes,
      });
      return;
    }

    navigation.navigate('FileBrowser', {
      shellId,
      shellName: browserShellName,
      initialPath: browserPath,
    });

    setTimeout(() => {
      isHandlingBrowserReturn.current = false;
    }, 0);
  }, [browserPath, browserShellName, navigation, shellId]);

  useEffect(() => {
    if (returnTo !== 'file_browser' || typeof navigation.addListener !== 'function') {
      return undefined;
    }

    const unsubscribe = navigation.addListener('beforeRemove', (event) => {
      if (isHandlingBrowserReturn.current) {
        return;
      }

      event.preventDefault();
      returnToFileBrowser();
    });

    return unsubscribe;
  }, [navigation, returnTo, returnToFileBrowser]);

  const handleGoBack = () => {
    if (returnTo === 'file_browser') {
      returnToFileBrowser();
      return;
    }

    if (navigation.canGoBack()) {
      navigation.goBack();
      return;
    }

    navigation.navigate('Main');
  };

  const styles = createStyles(theme);
  const canEdit = !isLoading && !error && isText;

  const renderBody = () => {
    if (isLoading) {
      return (
        <View style={styles.loadingContainer}>
          <FeedbackCard theme={theme}>
            <ActivityIndicator size="large" color={theme.colors.primary} />
            <Text style={styles.loadingText}>正在读取文件内容…</Text>
          </FeedbackCard>
        </View>
      );
    }

    if (error) {
      return (
        <View style={styles.errorContainer}>
          <FeedbackCard theme={theme}>
            <Text style={styles.errorText}>{error}</Text>
            <PillButton label="重试" onPress={loadFile} theme={theme} variant="primary" />
          </FeedbackCard>
        </View>
      );
    }

    if (!isText) {
      return (
        <View style={styles.binaryContainer}>
          <FeedbackCard theme={theme}>
            <Text style={styles.binaryIcon}>📎</Text>
            <Text style={styles.binaryTitle}>二进制文件</Text>
            <Text style={styles.binarySubtitle}>
              {displayFileName}
            </Text>
            <Text style={styles.binarySize}>
              大小: {formattedFileSize || '未知'}
            </Text>
          </FeedbackCard>
        </View>
      );
    }

    return (
      isEditing ? (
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
        <ScrollView style={styles.content} contentContainerStyle={styles.contentInner}>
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
      )
    );
  };

  return (
    <View style={styles.container}>
      <SafeAreaView edges={['top']} style={styles.topBarSafeArea}>
        <View style={styles.topBar}>
          <IconButton
            icon="‹"
            onPress={handleGoBack}
            theme={theme}
            variant="ghost"
            style={styles.topBarButton}
            iconStyle={styles.topBarIcon}
          />
        <View style={styles.topBarCopy}>
          <Text style={styles.topBarTitle} numberOfLines={1}>{displayTitle}</Text>
        </View>
          <View style={styles.topBarActions}>
            {isEditing ? (
              <>
                <PillButton
                  label="取消"
                  onPress={handleCancel}
                  theme={theme}
                  variant="ghost"
                  size="sm"
                />
                <PillButton
                  label="保存"
                  onPress={handleSave}
                  disabled={isSaving}
                  loading={isSaving}
                  theme={theme}
                  variant="primary"
                  size="sm"
                />
              </>
            ) : canEdit ? (
              <PillButton
                label="编辑"
                onPress={() => setIsEditing(true)}
                theme={theme}
                size="sm"
              />
            ) : null}
          </View>
        </View>
      </SafeAreaView>
      {renderBody()}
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
    paddingVertical: theme.spacing.xs + 2,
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
    backgroundColor: theme.colors.surface,
    padding: theme.spacing.lg,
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
    backgroundColor: theme.colors.surface,
  },
  errorText: {
    ...theme.typography.body,
    color: theme.colors.error,
    textAlign: 'center',
    marginBottom: theme.spacing.md,
  },
  binaryContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    padding: theme.spacing.lg,
    backgroundColor: theme.colors.surface,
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
  content: {
    flex: 1,
  },
  contentInner: {
    paddingHorizontal: theme.spacing.md,
    paddingTop: theme.spacing.sm,
    paddingBottom: theme.spacing.xl,
  },
  editor: {
    flex: 1,
    paddingHorizontal: theme.spacing.md,
    paddingTop: theme.spacing.sm,
    paddingBottom: theme.spacing.lg,
    backgroundColor: theme.colors.surface,
    fontSize: theme.typography.body.fontSize,
    color: theme.colors.text,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
    textAlignVertical: 'top',
  },
  plainText: {
    fontSize: theme.typography.body.fontSize,
    color: theme.colors.text,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
    lineHeight: 22,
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
