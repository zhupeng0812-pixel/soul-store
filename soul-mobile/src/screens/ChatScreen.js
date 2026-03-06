import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Animated,
  View,
  Text,
  TextInput,
  TouchableOpacity,
  FlatList,
  Modal,
  Pressable,
  StyleSheet,
  KeyboardAvoidingView,
  Dimensions,
  Platform,
  ActivityIndicator,
  Keyboard,
  InteractionManager,
} from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';
import Markdown from 'react-native-markdown-display';
import { useTheme } from '../contexts/ThemeContext';
import {
  sendChatMessage, 
  listChatMessages, 
  listChatSessions,
  createChatStream,
} from '../api/chat';
import { listShellFiles } from '../api/files';
import { getOpenClawInstance, getShell } from '../api/shells';
import dayjs from 'dayjs';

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
const AUTO_SCROLL_THRESHOLD = 96;
const STREAM_CONNECT_TIMEOUT = 1500;
const PENDING_REPLY_SYNC_DELAY = 2500;
const MAX_PENDING_REPLY_SYNC_ATTEMPTS = 12;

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

function formatFileSize(bytes) {
  if (bytes === undefined || bytes === null) return '';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  if (bytes < 1024 * 1024 * 1024) return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  return `${(bytes / 1024 / 1024 / 1024).toFixed(1)} GB`;
}

function sortEntries(entries = []) {
  return [...entries].sort((a, b) => {
    if (a.is_dir === b.is_dir) {
      return a.name.localeCompare(b.name, 'zh-Hans-CN');
    }
    return a.is_dir ? -1 : 1;
  });
}

function hasMarkdownSyntax(content = '') {
  return /```|`[^`]+`|\[.+\]\(.+\)|^#{1,6}\s|^\s*[-*]\s/m.test(content);
}

function normalizeChatMessage(message) {
  return {
    id: message.id,
    content: message.content,
    role: message.role,
    created_at: message.created_at,
    ...(message.role === 'assistant' ? { status: 'done' } : {}),
  };
}

function hasActiveAssistantTail(message) {
  return (
    message?.role === 'assistant' &&
    ['pending', 'streaming'].includes(message?.status)
  );
}

function createClientSessionKey() {
  return `session-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 8)}`;
}

function getHeaderStatus(shell, shellType) {
  if (!shell) {
    return {
      color: '#6b7280',
      text: '状态未知',
    };
  }

  const healthStatus = shell.health?.status || 'unknown';
  const deployStatus = shell.deploy_status || '';

  if (shellType === 'openclaw') {
    if (deployStatus === 'online' || shell.bridge_connected) {
      return {
        color: '#10b981',
        text: '在线',
      };
    }

    if (deployStatus === 'deployed') {
      return {
        color: '#f59e0b',
        text: '已部署，Bridge 离线',
      };
    }

    if (['configuring', 'deploying', 'connecting', 'pending', 'needs_redeploy'].includes(deployStatus)) {
      return {
        color: '#3b82f6',
        text: '部署中',
      };
    }

    if (deployStatus === 'failed') {
      return {
        color: '#ef4444',
        text: '部署失败',
      };
    }

    if (deployStatus === 'stopped') {
      return {
        color: '#6b7280',
        text: '已停止',
      };
    }
  }

  if (['online', 'healthy', 'running'].includes(healthStatus)) {
    return {
      color: '#10b981',
      text: '在线',
    };
  }

  if (['degraded', 'warning', 'disconnected'].includes(healthStatus)) {
    return {
      color: '#f59e0b',
      text: healthStatus,
    };
  }

  if (['offline', 'failed', 'stopped', 'error'].includes(healthStatus)) {
    return {
      color: '#ef4444',
      text: healthStatus,
    };
  }

  return {
    color: '#6b7280',
    text: deployStatus || healthStatus || '状态未知',
  };
}

// 消息气泡组件
function TypingIndicator({ styles }) {
  const dotAnimations = useRef([
    new Animated.Value(0.35),
    new Animated.Value(0.35),
    new Animated.Value(0.35),
  ]).current;

  useEffect(() => {
    const pulse = Animated.loop(
      Animated.stagger(
        160,
        dotAnimations.map((animation) => (
          Animated.sequence([
            Animated.timing(animation, {
              toValue: 1,
              duration: 320,
              useNativeDriver: true,
            }),
            Animated.timing(animation, {
              toValue: 0.35,
              duration: 320,
              useNativeDriver: true,
            }),
          ])
        ))
      )
    );

    pulse.start();

    return () => {
      pulse.stop();
    };
  }, [dotAnimations]);

  return (
    <View style={styles.typingIndicator} testID="typing-indicator">
      {dotAnimations.map((animation, index) => (
        <Animated.View
          key={index}
          style={[
            styles.typingDot,
            index < dotAnimations.length - 1 && styles.typingDotSpaced,
            {
              opacity: animation,
              transform: [{
                scale: animation.interpolate({
                  inputRange: [0.35, 1],
                  outputRange: [0.85, 1.15],
                }),
              }],
            },
          ]}
        />
      ))}
    </View>
  );
}

function MessageBubble({ message, isUser, theme }) {
  const styles = createBubbleStyles(theme);
  const senderLabel = isUser ? '你' : 'Soul';
  const avatarLabel = isUser ? '你' : 'AI';
  const shouldRenderMarkdown = !isUser && hasMarkdownSyntax(message.content || '');
  const isPending = !isUser && message.status === 'pending' && !message.content;
  
  return (
    <View style={styles.container}>
      <View style={[styles.avatar, isUser ? styles.userAvatar : styles.assistantAvatar]}>
        <Text style={[styles.avatarText, isUser && styles.userAvatarText]}>
          {avatarLabel}
        </Text>
      </View>
      <View style={styles.messageMain}>
        <View style={styles.metaRow}>
          <Text style={[styles.author, isUser && styles.userAuthor]}>{senderLabel}</Text>
          <Text style={styles.time}>
            {dayjs(message.created_at).format('HH:mm')}
          </Text>
        </View>
        <View style={[styles.card, isUser ? styles.userCard : styles.assistantCard]}>
          {isPending ? (
            <TypingIndicator styles={styles} />
          ) : isUser || !shouldRenderMarkdown ? (
            <Text style={styles.messageText}>{message.content}</Text>
          ) : (
            <Markdown
              style={markdownStyles(theme)}
            >
              {message.content || ''}
            </Markdown>
          )}
        </View>
      </View>
    </View>
  );
}

export default function ChatScreen() {
  const { theme } = useTheme();
  const insets = useSafeAreaInsets();
  const navigation = useNavigation();
  const route = useRoute();
  const { shellId, shellName, shellType } = route.params || {};
  
  const [messages, setMessages] = useState([]);
  const [inputText, setInputText] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [isStreaming, setIsStreaming] = useState(false);
  const [shell, setShell] = useState(null);
  const [sessionKey, setSessionKey] = useState(null);
  const [isFilesDrawerVisible, setIsFilesDrawerVisible] = useState(false);
  const [drawerPath, setDrawerPath] = useState('');
  const [drawerFiles, setDrawerFiles] = useState([]);
  const [isDrawerLoading, setIsDrawerLoading] = useState(false);
  const [drawerError, setDrawerError] = useState(null);
  const [composerHeight, setComposerHeight] = useState(88);
  const [keyboardOffset, setKeyboardOffset] = useState(0);
  
  const flatListRef = useRef(null);
  const streamCleanupRef = useRef(null);
  const streamingMessageRef = useRef('');
  const pendingReplyRecoveryTimerRef = useRef(null);
  const messagesRef = useRef([]);
  const hasInitialScrollRef = useRef(false);
  const messageCountRef = useRef(0);
  const autoScrollEnabledRef = useRef(true);
  const manualScrollLockRef = useRef(false);
  const isUserDraggingRef = useRef(false);
  const drawerWidth = Math.min(Dimensions.get('window').width * 0.82, 360);
  const drawerTranslateX = useRef(new Animated.Value(drawerWidth)).current;
  messageCountRef.current = messages.length;
  messagesRef.current = messages;

  const cleanupStream = useCallback(() => {
    if (streamCleanupRef.current) {
      streamCleanupRef.current();
      streamCleanupRef.current = null;
    }
  }, []);

  const clearPendingReplyRecovery = useCallback(() => {
    if (pendingReplyRecoveryTimerRef.current) {
      clearTimeout(pendingReplyRecoveryTimerRef.current);
      pendingReplyRecoveryTimerRef.current = null;
    }
  }, []);

  const updateLastAssistantMessage = useCallback((updater) => {
    setMessages((prev) => {
      if (prev.length === 0) {
        return prev;
      }

      const lastMessage = prev[prev.length - 1];
      if (!hasActiveAssistantTail(lastMessage)) {
        return prev;
      }

      const nextMessage = updater(lastMessage);
      if (!nextMessage) {
        return prev.slice(0, -1);
      }

      return [
        ...prev.slice(0, -1),
        nextMessage,
      ];
    });
  }, []);

  const syncSessionMessages = useCallback(async (
    targetSessionKey = sessionKey,
    options = {},
  ) => {
    const { preservePendingTail = false } = options;

    if (!targetSessionKey) {
      return;
    }

    try {
      const messagesData = await listChatMessages({
        instance_id: shellId,
        session_key: targetSessionKey,
        limit: 50,
      });

      const nextMessages = messagesData.map(normalizeChatMessage);
      setMessages((prev) => {
        if (!preservePendingTail) {
          return nextMessages;
        }

        const lastLocalMessage = prev[prev.length - 1];
        const lastServerMessage = nextMessages[nextMessages.length - 1];
        if (!hasActiveAssistantTail(lastLocalMessage)) {
          return nextMessages;
        }

        if (lastServerMessage?.role === 'assistant') {
          return nextMessages;
        }

        return [...nextMessages, lastLocalMessage];
      });
      return nextMessages;
    } catch (error) {
      console.log('Sync messages error:', error);
      return null;
    }
  }, [sessionKey, shellId]);

  const schedulePendingReplyRecovery = useCallback((targetSessionKey, attempt = 0) => {
    clearPendingReplyRecovery();

    pendingReplyRecoveryTimerRef.current = setTimeout(async () => {
      const lastMessage = messagesRef.current[messagesRef.current.length - 1];
      if (!hasActiveAssistantTail(lastMessage)) {
        clearPendingReplyRecovery();
        return;
      }

      const syncedMessages = await syncSessionMessages(targetSessionKey, { preservePendingTail: true });
      const lastSyncedMessage = syncedMessages?.[syncedMessages.length - 1];
      if (lastSyncedMessage?.role === 'assistant') {
        setIsStreaming(false);
        setIsLoading(false);
        clearPendingReplyRecovery();
        cleanupStream();
        return;
      }

      if (attempt + 1 < MAX_PENDING_REPLY_SYNC_ATTEMPTS) {
        schedulePendingReplyRecovery(targetSessionKey, attempt + 1);
        return;
      }

      clearPendingReplyRecovery();
    }, PENDING_REPLY_SYNC_DELAY);
  }, [cleanupStream, clearPendingReplyRecovery, syncSessionMessages]);

  const getDistanceFromBottom = useCallback((nativeEvent) => {
    const contentHeight = nativeEvent?.contentSize?.height ?? 0;
    const visibleHeight = nativeEvent?.layoutMeasurement?.height ?? 0;
    const offsetY = nativeEvent?.contentOffset?.y ?? 0;
    return Math.max(0, contentHeight - visibleHeight - offsetY);
  }, []);

  const updateAutoScrollState = useCallback((nativeEvent, options = {}) => {
    const { allowUnlock = true } = options;
    const distanceFromBottom = getDistanceFromBottom(nativeEvent);

    if (distanceFromBottom <= AUTO_SCROLL_THRESHOLD && allowUnlock) {
      manualScrollLockRef.current = false;
      autoScrollEnabledRef.current = true;
      return;
    }

    if (manualScrollLockRef.current || distanceFromBottom > AUTO_SCROLL_THRESHOLD) {
      autoScrollEnabledRef.current = false;
    }
  }, []);

  const loadDrawerFiles = useCallback(async (path = drawerPath) => {
    setIsDrawerLoading(true);
    setDrawerError(null);

    try {
      const data = await listShellFiles(shellId, path);
      setDrawerPath(path);
      setDrawerFiles(sortEntries(data.entries || []));
    } catch (error) {
      console.log('Load drawer files error:', error);
      setDrawerError(error.message || '加载文件失败');
    } finally {
      setIsDrawerLoading(false);
    }
  }, [drawerPath, shellId]);

  const closeFilesDrawer = useCallback(() => {
    Animated.timing(drawerTranslateX, {
      toValue: drawerWidth,
      duration: 180,
      useNativeDriver: true,
    }).start(() => {
      setIsFilesDrawerVisible(false);
    });
  }, [drawerTranslateX, drawerWidth]);

  const dismissFilesDrawerImmediately = useCallback(() => {
    drawerTranslateX.stopAnimation();
    drawerTranslateX.setValue(drawerWidth);
    setIsFilesDrawerVisible(false);
  }, [drawerTranslateX, drawerWidth]);

  const openFilesDrawer = useCallback(() => {
    setIsFilesDrawerVisible(true);
    drawerTranslateX.setValue(drawerWidth);
    Animated.timing(drawerTranslateX, {
      toValue: 0,
      duration: 220,
      useNativeDriver: true,
    }).start();
    loadDrawerFiles(drawerPath);
  }, [drawerPath, drawerTranslateX, drawerWidth, loadDrawerFiles]);

  const handleDrawerItemPress = useCallback((item) => {
    const itemPath = drawerPath ? `${drawerPath}/${item.name}` : (item.path || item.name);

    if (item.is_dir) {
      loadDrawerFiles(itemPath);
      return;
    }

    dismissFilesDrawerImmediately();
    navigation.navigate('FileViewer', {
      shellId,
      filePath: itemPath,
      fileName: item.name,
      fileSize: item.size,
    });
  }, [dismissFilesDrawerImmediately, drawerPath, loadDrawerFiles, navigation, shellId]);

  const handleDrawerBack = useCallback(() => {
    if (!drawerPath) return;

    const parts = drawerPath.split('/');
    parts.pop();
    loadDrawerFiles(parts.join('/'));
  }, [drawerPath, loadDrawerFiles]);

  const handleGoBack = useCallback(() => {
    if (navigation.canGoBack()) {
      navigation.goBack();
      return;
    }
    navigation.navigate('Main');
  }, [navigation]);

  // 加载 Shell 详情
  useEffect(() => {
    async function loadShell() {
      try {
        const data = shellType === 'openclaw'
          ? await getOpenClawInstance(shellId)
          : await getShell(shellId);
        setShell(data);
      } catch (error) {
        console.log('Load shell error:', error);
      }
    }
    loadShell();
  }, [shellId, shellType]);

  // 加载历史消息
  useEffect(() => {
    async function loadMessages() {
      try {
        hasInitialScrollRef.current = false;
        autoScrollEnabledRef.current = true;
        manualScrollLockRef.current = false;
        clearPendingReplyRecovery();
        const sessions = await listChatSessions({ 
          instance_id: shellId,
          limit: 10,
        });
        
        if (sessions.length > 0) {
          // 使用最新的会话
          const latestSession = sessions[0];
          setSessionKey(latestSession.session_key);
          
          const messagesData = await listChatMessages({
            instance_id: shellId,
            session_key: latestSession.session_key,
            limit: 50,
          });

          setMessages(messagesData.map(normalizeChatMessage));
        } else {
          setSessionKey(null);
          setMessages([]);
        }
      } catch (error) {
        console.log('Load messages error:', error);
      }
    }
    
    loadMessages();
  }, [shellId]);

  // 清理 SSE 连接
  useEffect(() => {
    return () => {
      cleanupStream();
      clearPendingReplyRecovery();
    };
  }, [cleanupStream, clearPendingReplyRecovery]);

  useEffect(() => {
    if (Platform.OS !== 'android') {
      return undefined;
    }

    const handleKeyboardShow = (event) => {
      const windowHeight = Dimensions.get('window').height;
      const keyboardTop = event?.endCoordinates?.screenY ?? windowHeight;
      const overlap = Math.max(0, windowHeight - keyboardTop);
      setKeyboardOffset(overlap);
      if (autoScrollEnabledRef.current) {
        InteractionManager.runAfterInteractions(() => {
          scrollToBottom(false);
        });
      }
    };

    const handleKeyboardHide = () => {
      setKeyboardOffset(0);
      if (autoScrollEnabledRef.current) {
        InteractionManager.runAfterInteractions(() => {
          scrollToBottom(false);
        });
      }
    };

    const showSub = Keyboard.addListener('keyboardDidShow', handleKeyboardShow);
    const hideSub = Keyboard.addListener('keyboardDidHide', handleKeyboardHide);

    return () => {
      showSub.remove();
      hideSub.remove();
    };
  }, []);

  const openChatStream = useCallback((targetSessionKey) => {
    cleanupStream();

    return new Promise((resolve) => {
      let settled = false;
      const settle = (isConnected) => {
        if (settled) {
          return;
        }
        settled = true;
        clearTimeout(connectTimeout);
        resolve(isConnected);
      };
      const connectTimeout = setTimeout(() => {
        settle(false);
      }, STREAM_CONNECT_TIMEOUT);

      streamCleanupRef.current = createChatStream(
        shellId,
        targetSessionKey,
        {
          onConnected: () => {
            settle(true);
          },
          onToken: (delta) => {
            schedulePendingReplyRecovery(targetSessionKey);

            const lastMessage = messagesRef.current[messagesRef.current.length - 1];
            if (!hasActiveAssistantTail(lastMessage)) {
              return;
            }

            streamingMessageRef.current += delta;
            updateLastAssistantMessage((currentLastMessage) => {
              return {
                ...currentLastMessage,
                content: streamingMessageRef.current,
                status: 'streaming',
              };
            });
          },
          onMessage: (message) => {
            clearPendingReplyRecovery();

            const resolvedSessionKey = message.sessionKey || targetSessionKey;
            const lastMessage = messagesRef.current[messagesRef.current.length - 1];
            if (hasActiveAssistantTail(lastMessage)) {
              updateLastAssistantMessage((currentLastMessage) => {
                return {
                  ...currentLastMessage,
                  id: message.id || currentLastMessage.id,
                  content: message.content || streamingMessageRef.current,
                  status: 'done',
                };
              });
            } else {
              void syncSessionMessages(resolvedSessionKey);
            }

            setIsStreaming(false);
            setIsLoading(false);
            settle(true);
            cleanupStream();
          },
          onError: (error, meta = {}) => {
            console.log('Stream error:', error);

            if (meta.type === 'chat') {
              clearPendingReplyRecovery();
              setIsStreaming(false);
              setIsLoading(false);
              settle(false);
              updateLastAssistantMessage((lastMessage) => {
                if (!lastMessage.content) {
                  return null;
                }

                return {
                  ...lastMessage,
                  status: 'done',
                };
              });
              cleanupStream();
              Toast.show({
                type: 'error',
                text1: '消息接收失败',
                text2: error,
              });
              return;
            }

            settle(false);

            const lastMessage = messagesRef.current[messagesRef.current.length - 1];
            if (hasActiveAssistantTail(lastMessage)) {
              schedulePendingReplyRecovery(targetSessionKey);
            }
          },
          onReconnecting: (attempt) => {
            console.log(`Reconnecting... attempt ${attempt}`);
          },
        }
      );
    });
  }, [
    cleanupStream,
    clearPendingReplyRecovery,
    schedulePendingReplyRecovery,
    shellId,
    syncSessionMessages,
    updateLastAssistantMessage,
  ]);

  // 发送消息
  const handleSend = useCallback(async () => {
    if (!inputText.trim() || isStreaming) return;

    if (shellType && shellType !== 'openclaw') {
      Toast.show({
        type: 'error',
        text1: '暂不支持聊天',
        text2: '移动端当前仅支持 OpenClaw 实例聊天',
      });
      return;
    }
    
    const userMessage = inputText.trim();
    setInputText('');
    autoScrollEnabledRef.current = true;
    manualScrollLockRef.current = false;
    clearPendingReplyRecovery();
    
    // 添加用户消息到列表
    const newUserMessage = {
      id: `user-${Date.now()}`,
      content: userMessage,
      role: 'user',
      created_at: new Date().toISOString(),
    };
    
    setMessages(prev => [...prev, newUserMessage]);
    setIsLoading(true);
    streamingMessageRef.current = '';
    
    try {
      const activeSessionKey = sessionKey || createClientSessionKey();
      if (!sessionKey) {
        setSessionKey(activeSessionKey);
      }

      await openChatStream(activeSessionKey);

      setIsStreaming(true);
      
      // 添加一个空的助手消息用于流式显示
      const assistantMessageId = `assistant-${Date.now()}`;
      setMessages(prev => [...prev, {
        id: assistantMessageId,
        content: '',
        role: 'assistant',
        created_at: new Date().toISOString(),
        status: 'pending',
      }]);

      const sendResult = await sendChatMessage({
        instance_id: shellId,
        message: userMessage,
        session_key: activeSessionKey,
      });

      setSessionKey(sendResult.session_key || activeSessionKey);
      setIsLoading(false);
      schedulePendingReplyRecovery(sendResult.session_key || activeSessionKey);
      
    } catch (error) {
      cleanupStream();
      clearPendingReplyRecovery();
      setIsLoading(false);
      setIsStreaming(false);
      updateLastAssistantMessage(() => null);
      Toast.show({
        type: 'error',
        text1: '发送失败',
        text2: error.message || '请稍后重试',
      });
    }
  }, [
    cleanupStream,
    clearPendingReplyRecovery,
    inputText,
    isStreaming,
    openChatStream,
    schedulePendingReplyRecovery,
    sessionKey,
    shellId,
    shellType,
    updateLastAssistantMessage,
  ]);

  // 滚动到底部
  const scrollToBottom = useCallback((animated = true) => {
    if (!flatListRef.current || messageCountRef.current === 0) {
      return;
    }
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        flatListRef.current?.scrollToEnd({ animated });
      });
    });
  }, []);

  // 消息变化时滚动到底部
  useEffect(() => {
    if (messages.length === 0) {
      hasInitialScrollRef.current = false;
      autoScrollEnabledRef.current = true;
      manualScrollLockRef.current = false;
      return;
    }

    const shouldAnimate = hasInitialScrollRef.current && !isStreaming;
    if (!hasInitialScrollRef.current || autoScrollEnabledRef.current) {
      InteractionManager.runAfterInteractions(() => {
        scrollToBottom(shouldAnimate);
        hasInitialScrollRef.current = true;
      });
      return;
    }

    hasInitialScrollRef.current = true;
  }, [isStreaming, messages.length, scrollToBottom]);

  const styles = createStyles(theme);
  const headerStatus = getHeaderStatus(shell, shellType);
  const renderDrawerFileItem = ({ item }) => (
    <TouchableOpacity
      style={styles.drawerFileItem}
      onPress={() => handleDrawerItemPress(item)}
      activeOpacity={0.7}
    >
      <Text style={styles.drawerFileIcon}>{getFileIcon(item.name, item.is_dir)}</Text>
      <View style={styles.drawerFileInfo}>
        <Text style={styles.drawerFileName} numberOfLines={1}>
          {item.name}
        </Text>
        <Text style={styles.drawerFileMeta}>
          {item.is_dir ? '文件夹' : formatFileSize(item.size)}
        </Text>
      </View>
      <Text style={styles.drawerFileArrow}>›</Text>
    </TouchableOpacity>
  );

  // 渲染输入区域
  const renderInput = () => (
    <View
      style={[
        styles.inputShell,
        {
          paddingBottom: Math.max(insets.bottom, theme.spacing.sm),
          marginBottom: Platform.OS === 'android' ? keyboardOffset : 0,
        },
      ]}
      onLayout={(event) => {
        setComposerHeight(event.nativeEvent.layout.height);
      }}
    >
      <View style={styles.inputContainer}>
        <TextInput
          style={styles.input}
          value={inputText}
          onChangeText={setInputText}
          placeholder="输入消息..."
          placeholderTextColor={theme.colors.textTertiary}
          multiline
          maxLength={4000}
          editable={!isStreaming}
          textAlignVertical="top"
          blurOnSubmit={false}
        />
        <TouchableOpacity
          style={[
            styles.sendButton,
            (!inputText.trim() || isStreaming) && styles.sendButtonDisabled,
          ]}
          onPress={handleSend}
          disabled={!inputText.trim() || isStreaming}
        >
          {isLoading ? (
            <ActivityIndicator size="small" color="#fff" />
          ) : (
            <Text style={styles.sendButtonText}>➤</Text>
          )}
        </TouchableOpacity>
      </View>
    </View>
  );

  const renderFilesDrawer = () => (
    <Modal
      transparent
      visible={isFilesDrawerVisible}
      animationType="none"
      onRequestClose={closeFilesDrawer}
    >
      <View style={styles.drawerModal}>
        <Pressable style={styles.drawerOverlay} onPress={closeFilesDrawer} />
        <Animated.View
          style={[
            styles.drawerPanel,
            {
              width: drawerWidth,
              backgroundColor: theme.colors.surface,
              borderLeftColor: theme.colors.border,
              transform: [{ translateX: drawerTranslateX }],
            },
          ]}
        >
          <View style={styles.drawerHeader}>
            <View style={styles.drawerHeaderText}>
              <Text style={styles.drawerTitle}>实例文件</Text>
              <Text style={styles.drawerPath} numberOfLines={2}>
                {drawerPath || '根目录'}
              </Text>
            </View>
            <TouchableOpacity style={styles.drawerCloseButton} onPress={closeFilesDrawer}>
              <Text style={styles.drawerCloseText}>✕</Text>
            </TouchableOpacity>
          </View>

          <View style={styles.drawerToolbar}>
            <TouchableOpacity style={styles.drawerToolbarButton} onPress={() => loadDrawerFiles('')}>
              <Text style={styles.drawerToolbarText}>根目录</Text>
            </TouchableOpacity>
            <TouchableOpacity
              style={[
                styles.drawerToolbarButton,
                !drawerPath && styles.drawerToolbarButtonDisabled,
              ]}
              onPress={handleDrawerBack}
              disabled={!drawerPath}
            >
              <Text
                style={[
                  styles.drawerToolbarText,
                  !drawerPath && styles.drawerToolbarTextDisabled,
                ]}
              >
                上级
              </Text>
            </TouchableOpacity>
          </View>

          {isDrawerLoading ? (
            <View style={styles.drawerLoading}>
              <ActivityIndicator size="large" color={theme.colors.primary} />
              <Text style={styles.drawerLoadingText}>加载文件中...</Text>
            </View>
          ) : drawerError ? (
            <View style={styles.drawerError}>
              <Text style={styles.drawerErrorText}>{drawerError}</Text>
              <TouchableOpacity
                style={styles.drawerRetryButton}
                onPress={() => loadDrawerFiles(drawerPath)}
              >
                <Text style={styles.drawerRetryButtonText}>重试</Text>
              </TouchableOpacity>
            </View>
          ) : (
            <FlatList
              data={drawerFiles}
              keyExtractor={(item) => String(item.path)}
              renderItem={renderDrawerFileItem}
              contentContainerStyle={styles.drawerListContent}
              ListEmptyComponent={
                <View style={styles.drawerEmpty}>
                  <Text style={styles.drawerEmptyIcon}>📂</Text>
                  <Text style={styles.drawerEmptyText}>当前目录为空</Text>
                </View>
              }
            />
          )}
        </Animated.View>
      </View>
    </Modal>
  );

  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      style={styles.container}
      keyboardVerticalOffset={Platform.OS === 'ios' ? insets.top + 12 : 0}
    >
      {/* 顶部 Shell 信息 */}
      <View style={[styles.header, { paddingTop: insets.top + theme.spacing.xs }]}>
        <View style={styles.headerTop}>
          <TouchableOpacity style={styles.headerNavButton} onPress={handleGoBack}>
            <Text style={styles.headerNavIcon}>‹</Text>
          </TouchableOpacity>
          <View style={styles.headerMain}>
            <View style={styles.headerChatBadge}>
              <Text style={styles.headerChatIcon}>💬</Text>
            </View>
            <Text style={styles.headerTitle} numberOfLines={1}>
              {shellName || '当前会话'}
            </Text>
            {shell && (
              <View style={styles.headerStatusBadge}>
                <View style={[
                  styles.statusIndicator,
                  { backgroundColor: headerStatus.color }
                ]} />
                <Text style={styles.headerStatusText} numberOfLines={1}>
                  {headerStatus.text}
                </Text>
              </View>
            )}
          </View>
          <TouchableOpacity style={styles.headerActionButton} onPress={openFilesDrawer}>
            <Text style={styles.headerActionIcon}>📁</Text>
          </TouchableOpacity>
        </View>
      </View>

      {/* 消息列表 */}
      <FlatList
        ref={flatListRef}
        data={messages}
        extraData={messages}
        keyExtractor={(item) => String(item.id)}
        renderItem={({ item }) => (
          <MessageBubble
            message={item}
            isUser={item.role === 'user'}
            theme={theme}
          />
        )}
        style={styles.messagesList}
        contentContainerStyle={[
          styles.messagesContainer,
          {
            paddingBottom: composerHeight + keyboardOffset + Math.max(insets.bottom, theme.spacing.sm) + theme.spacing.lg,
          },
        ]}
        keyboardDismissMode={Platform.OS === 'ios' ? 'interactive' : 'on-drag'}
        keyboardShouldPersistTaps="handled"
        scrollEventThrottle={16}
        showsVerticalScrollIndicator={false}
        onScrollBeginDrag={() => {
          isUserDraggingRef.current = true;
          manualScrollLockRef.current = true;
          autoScrollEnabledRef.current = false;
        }}
        onScrollEndDrag={({ nativeEvent }) => {
          isUserDraggingRef.current = false;
          updateAutoScrollState(nativeEvent, { allowUnlock: true });
        }}
        onMomentumScrollEnd={({ nativeEvent }) => {
          isUserDraggingRef.current = false;
          updateAutoScrollState(nativeEvent, { allowUnlock: true });
        }}
        onScroll={({ nativeEvent }) => {
          updateAutoScrollState(nativeEvent, {
            allowUnlock: !isUserDraggingRef.current,
          });
        }}
        onContentSizeChange={() => {
          if (!hasInitialScrollRef.current || autoScrollEnabledRef.current) {
            scrollToBottom(isStreaming ? false : hasInitialScrollRef.current);
          }
        }}
        onLayout={() => {
          if (!hasInitialScrollRef.current || autoScrollEnabledRef.current) {
            scrollToBottom(false);
          }
        }}
      />

      {/* 输入区域 */}
      {renderInput()}

      {renderFilesDrawer()}
    </KeyboardAvoidingView>
  );
}

const createStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.background,
  },
  header: {
    backgroundColor: theme.colors.surface,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  headerTop: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
  },
  headerNavButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: theme.spacing.xs,
    backgroundColor: theme.colors.surfaceVariant,
  },
  headerNavIcon: {
    fontSize: 28,
    lineHeight: 28,
    color: theme.colors.text,
    marginTop: -2,
  },
  headerMain: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    minWidth: 0,
  },
  headerChatBadge: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    marginRight: theme.spacing.sm,
    backgroundColor: theme.colors.surfaceVariant,
  },
  headerChatIcon: {
    fontSize: 16,
  },
  headerTitle: {
    ...theme.typography.body,
    fontWeight: '600',
    color: theme.colors.text,
    flexShrink: 1,
  },
  headerStatusBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    maxWidth: '48%',
    marginLeft: theme.spacing.sm,
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 6,
    borderRadius: 999,
    borderWidth: 1,
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.background,
  },
  statusIndicator: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 6,
  },
  headerStatusText: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    flexShrink: 1,
  },
  headerActionButton: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  headerActionIcon: {
    fontSize: 20,
  },
  messagesList: {
    flex: 1,
  },
  messagesContainer: {
    paddingHorizontal: theme.spacing.md,
    paddingTop: theme.spacing.sm,
  },
  inputShell: {
    backgroundColor: theme.colors.surface,
    borderTopWidth: 1,
    borderTopColor: theme.colors.border,
    paddingHorizontal: theme.spacing.md,
    paddingTop: theme.spacing.sm,
  },
  inputContainer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.sm,
    backgroundColor: theme.colors.background,
    borderRadius: theme.borderRadius.xl,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  input: {
    flex: 1,
    minHeight: 44,
    maxHeight: 140,
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.sm,
    fontSize: theme.typography.body.fontSize,
    color: theme.colors.text,
    backgroundColor: 'transparent',
  },
  sendButton: {
    width: 42,
    height: 42,
    borderRadius: 21,
    backgroundColor: theme.colors.primary,
    justifyContent: 'center',
    alignItems: 'center',
    marginLeft: theme.spacing.sm,
  },
  sendButtonDisabled: {
    backgroundColor: theme.colors.border,
  },
  sendButtonText: {
    color: '#fff',
    fontSize: 20,
    marginLeft: 2,
  },
  drawerModal: {
    flex: 1,
    flexDirection: 'row',
    justifyContent: 'flex-end',
  },
  drawerOverlay: {
    ...StyleSheet.absoluteFillObject,
    backgroundColor: 'rgba(17, 24, 39, 0.28)',
  },
  drawerPanel: {
    flex: 1,
    maxWidth: 360,
    borderLeftWidth: 1,
    shadowColor: '#000',
    shadowOffset: { width: -4, height: 0 },
    shadowOpacity: 0.15,
    shadowRadius: 10,
    elevation: 8,
  },
  drawerHeader: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    justifyContent: 'space-between',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  drawerHeaderText: {
    flex: 1,
    paddingRight: theme.spacing.sm,
  },
  drawerTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  drawerPath: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
  },
  drawerCloseButton: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  drawerCloseText: {
    color: theme.colors.textSecondary,
    fontSize: 16,
    fontWeight: '600',
  },
  drawerToolbar: {
    flexDirection: 'row',
    gap: theme.spacing.sm,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  drawerToolbarButton: {
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.md,
    backgroundColor: theme.colors.surfaceVariant,
  },
  drawerToolbarButtonDisabled: {
    opacity: 0.5,
  },
  drawerToolbarText: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '600',
  },
  drawerToolbarTextDisabled: {
    color: theme.colors.textTertiary,
  },
  drawerLoading: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  drawerLoadingText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.md,
  },
  drawerError: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    padding: theme.spacing.lg,
  },
  drawerErrorText: {
    ...theme.typography.body,
    color: theme.colors.error,
    textAlign: 'center',
    marginBottom: theme.spacing.md,
  },
  drawerRetryButton: {
    backgroundColor: theme.colors.primary,
    paddingHorizontal: theme.spacing.lg,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.md,
  },
  drawerRetryButtonText: {
    color: '#fff',
    fontWeight: '600',
  },
  drawerListContent: {
    paddingBottom: theme.spacing.xl,
  },
  drawerFileItem: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  drawerFileIcon: {
    fontSize: 22,
    width: 32,
    textAlign: 'center',
    marginRight: theme.spacing.sm,
  },
  drawerFileInfo: {
    flex: 1,
  },
  drawerFileName: {
    ...theme.typography.body,
    color: theme.colors.text,
  },
  drawerFileMeta: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  drawerFileArrow: {
    color: theme.colors.textTertiary,
    fontSize: 18,
  },
  drawerEmpty: {
    alignItems: 'center',
    paddingVertical: theme.spacing.xl * 2,
  },
  drawerEmptyIcon: {
    fontSize: 48,
    marginBottom: theme.spacing.md,
  },
  drawerEmptyText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
  },
});

const createBubbleStyles = (theme) => StyleSheet.create({
  container: {
    width: '100%',
    flexDirection: 'row',
    alignItems: 'flex-start',
    marginBottom: theme.spacing.md,
  },
  avatar: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
    marginTop: 2,
    marginRight: theme.spacing.sm,
  },
  assistantAvatar: {
    backgroundColor: theme.colors.surfaceVariant,
  },
  userAvatar: {
    backgroundColor: theme.colors.primary,
  },
  avatarText: {
    ...theme.typography.caption,
    color: theme.colors.text,
    fontWeight: '700',
  },
  userAvatarText: {
    color: '#fff',
  },
  messageMain: {
    flex: 1,
    minWidth: 0,
  },
  metaRow: {
    flexDirection: 'row',
    alignItems: 'center',
    marginBottom: theme.spacing.xs,
  },
  author: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  userAuthor: {
    color: theme.colors.primaryDark,
  },
  time: {
    ...theme.typography.caption,
    color: theme.colors.textTertiary,
    marginLeft: theme.spacing.sm,
  },
  card: {
    alignSelf: 'stretch',
    borderRadius: theme.borderRadius.lg,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.md,
    borderWidth: 1,
    flexShrink: 1,
    overflow: 'hidden',
  },
  assistantCard: {
    backgroundColor: theme.colors.surface,
    borderColor: theme.colors.border,
  },
  userCard: {
    backgroundColor: `${theme.colors.primary}14`,
    borderColor: `${theme.colors.primary}2e`,
  },
  messageText: {
    color: theme.colors.text,
    fontSize: theme.typography.body.fontSize,
    lineHeight: 22,
    flexShrink: 1,
  },
  typingIndicator: {
    flexDirection: 'row',
    alignItems: 'center',
    minHeight: 22,
  },
  typingDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    backgroundColor: theme.colors.textSecondary,
  },
  typingDotSpaced: {
    marginRight: 6,
  },
});

const markdownStyles = (theme) => ({
  body: {
    color: theme.colors.text,
    fontSize: theme.typography.body.fontSize,
    lineHeight: 22,
    marginTop: 0,
    marginBottom: 0,
  },
  text: {
    color: theme.colors.text,
    fontSize: theme.typography.body.fontSize,
    lineHeight: 22,
  },
  heading1: {
    fontSize: 20,
    fontWeight: 'bold',
    marginVertical: theme.spacing.sm,
    color: theme.colors.text,
  },
  heading2: {
    fontSize: 18,
    fontWeight: 'bold',
    marginVertical: theme.spacing.sm,
    color: theme.colors.text,
  },
  heading3: {
    fontSize: 16,
    fontWeight: 'bold',
    marginVertical: theme.spacing.xs,
    color: theme.colors.text,
  },
  paragraph: {
    marginTop: 0,
    marginBottom: theme.spacing.sm,
    lineHeight: 22,
    color: theme.colors.text,
  },
  code_inline: {
    backgroundColor: theme.colors.surface,
    paddingHorizontal: 4,
    paddingVertical: 2,
    borderRadius: theme.borderRadius.xs,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
    fontSize: 14,
  },
  code_block: {
    backgroundColor: theme.colors.surface,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    marginVertical: theme.spacing.sm,
    fontFamily: Platform.OS === 'ios' ? 'Courier' : 'monospace',
  },
  fence: {
    backgroundColor: theme.colors.surface,
    padding: theme.spacing.md,
    borderRadius: theme.borderRadius.md,
    marginVertical: theme.spacing.sm,
  },
  bullet_list: {
    marginLeft: theme.spacing.md,
  },
  ordered_list: {
    marginLeft: theme.spacing.md,
  },
  list_item: {
    marginVertical: theme.spacing.xs,
  },
  bullet_list_icon: {
    color: theme.colors.text,
  },
  ordered_list_icon: {
    color: theme.colors.text,
  },
  link: {
    color: theme.colors.primary,
  },
  strong: {
    color: theme.colors.text,
    fontWeight: '700',
  },
  em: {
    color: theme.colors.text,
  },
});
