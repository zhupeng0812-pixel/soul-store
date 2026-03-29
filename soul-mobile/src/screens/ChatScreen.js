import React, { useState, useEffect, useRef, useCallback } from 'react';
import {
  Animated,
  View,
  Text,
  TextInput,
  TouchableOpacity,
  FlatList,
  ScrollView,
  Modal,
  Pressable,
  StyleSheet,
  Keyboard,
  KeyboardAvoidingView,
  Dimensions,
  Platform,
  ActivityIndicator,
  InteractionManager,
  Image,
  Alert,
} from 'react-native';
import { useNavigation, useRoute } from '@react-navigation/native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';
import Toast from 'react-native-toast-message';
import Markdown from 'react-native-markdown-display';
import * as Clipboard from 'expo-clipboard';
import * as DocumentPicker from 'expo-document-picker';
import * as ImagePicker from 'expo-image-picker';
import { useTheme } from '../contexts/ThemeContext';
import { IconButton, PillButton, StatusBadge } from '../components/ui/Actions';
import {
  sendChatMessage,
  listChatMessages,
  listChatSessions,
  createChatStream,
  deleteChatSession,
  updateChatSession,
  updateChatSessionTitle,
} from '../api/chat';
import { getFileDownloadUrl, uploadShellFile } from '../api/files';
import { listInstanceModels } from '../api/models';
import { getOpenClawInstance, getShell } from '../api/shells';
import { appendSessionsByKey } from '../utils/chatSessions';
import {
  findChatModelBinding,
  findChatModelBindingByTarget,
  formatChatModelLabel,
  getChatModelDisplayName,
  modelSupportsImageInput,
  normalizeChatModelName,
  resolveChatModelBadge,
  resolveDefaultChatModelBinding,
  resolveStoredChatModelFullName,
  sortChatModelBindings,
} from '../utils/chatModels';
import {
  buildRuntimeTraceMarkdown,
  buildRuntimeTraceMessageId,
  createRuntimeTraceSnapshot,
  formatRuntimeStatusPhase,
  formatRuntimeToolPhase,
  getRuntimeTraceDetail,
  getRuntimeTraceScope,
  getRuntimeTraceTimestamp,
  getRuntimeTraceTitle,
  isRuntimeTraceMessage,
  mergeMessagesWithRuntimeTraces,
  normalizeRuntimeTraceText,
} from '../utils/chatRuntimeTrace';
import {
  createDeferredScrollToBottomController,
  getDistanceFromBottom,
  shouldAutoScrollMessageViewport,
} from '../utils/chatViewport';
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
const MAX_IMAGE_ATTACHMENT_SIZE = 5 * 1024 * 1024;
const MAX_FILE_ATTACHMENT_SIZE = 20 * 1024 * 1024;
const SESSION_PAGE_SIZE = 20;
const COMPOSER_MIN_INPUT_HEIGHT = 36;
const COMPOSER_MAX_INPUT_HEIGHT = 160;
const DEFAULT_CHAT_REASONING_LEVEL = 'stream';
const DEFAULT_CHAT_VERBOSE_LEVEL = 'full';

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

function hasMarkdownSyntax(content = '') {
  return /```|`[^`]+`|\[.+\]\(.+\)|^#{1,6}\s|^\s*[-*]\s/m.test(content);
}

function normalizeChatMessage(message) {
  return {
    id: message.id,
    content: message.content,
    role: message.role,
    created_at: message.created_at,
    attachments: message.attachments || [],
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

function getSessionTitle(session) {
  if (!session) {
    return '新会话';
  }
  return session.title || session.first_message || session.session_key;
}

function formatSessionTime(value) {
  if (!value) {
    return '';
  }
  const timestamp = dayjs(value);
  if (!timestamp.isValid()) {
    return '';
  }
  return timestamp.format('MM-DD HH:mm');
}

function matchesSessionQuery(session, query) {
  const normalizedQuery = String(query || '').trim().toLowerCase();
  if (!normalizedQuery) {
    return true;
  }

  return [
    session?.title,
    session?.first_message,
    session?.session_key,
  ]
    .filter(Boolean)
    .some((value) => String(value).toLowerCase().includes(normalizedQuery));
}

function isImageAttachment(attachment) {
  return attachment?.type === 'image' || attachment?.mime_type?.startsWith('image/');
}

function sanitizeAttachmentName(filename = '') {
  const trimmed = String(filename || '').trim();
  if (!trimmed) {
    return `attachment-${Date.now()}`;
  }

  return trimmed
    .replace(/[^a-zA-Z0-9._-]+/g, '-')
    .replace(/-+/g, '-')
    .replace(/^-|-$/g, '')
    || `attachment-${Date.now()}`;
}

function buildAttachmentUploadPath(filename) {
  return `uploads/${Date.now()}-${Math.random().toString(36).slice(2, 8)}-${sanitizeAttachmentName(filename)}`;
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

function ChatAttachmentCard({ attachment, shellId, onPress, theme }) {
  const styles = createBubbleStyles(theme);
  const [imageSource, setImageSource] = useState(() => (
    attachment.preview_uri ? { uri: attachment.preview_uri } : null
  ));

  useEffect(() => {
    let isMounted = true;

    async function resolveImageSource() {
      if (!isImageAttachment(attachment)) {
        setImageSource(null);
        return;
      }

      if (attachment.preview_uri) {
        setImageSource({ uri: attachment.preview_uri });
        return;
      }

      if (!attachment.path) {
        setImageSource(null);
        return;
      }

      try {
        const remoteSource = await getFileDownloadUrl(shellId, attachment.path);
        if (isMounted) {
          setImageSource({
            uri: remoteSource.url,
            headers: remoteSource.headers,
          });
        }
      } catch (error) {
        if (isMounted) {
          setImageSource(null);
        }
      }
    }

    void resolveImageSource();

    return () => {
      isMounted = false;
    };
  }, [attachment, shellId]);

  return (
    <TouchableOpacity
      style={styles.attachmentCard}
      activeOpacity={0.78}
      onPress={() => onPress?.(attachment, imageSource)}
    >
      {isImageAttachment(attachment) && imageSource ? (
        <Image source={imageSource} style={styles.attachmentPreviewImage} resizeMode="cover" />
      ) : (
        <View style={styles.attachmentIconContainer}>
          <Text style={styles.attachmentIcon}>{getFileIcon(attachment.name, false)}</Text>
        </View>
      )}
      <View style={styles.attachmentContent}>
        <Text style={styles.attachmentName} numberOfLines={1}>
          {attachment.name}
        </Text>
        <Text style={styles.attachmentMeta} numberOfLines={1}>
          {isImageAttachment(attachment) ? '图片' : '文件'}
          {attachment.size ? ` · ${formatFileSize(attachment.size)}` : ''}
        </Text>
      </View>
    </TouchableOpacity>
  );
}

function MessageBubble({
  message,
  isUser,
  isTraceExpanded,
  theme,
  shellId,
  onOpenAttachment,
  onToggleTrace,
}) {
  const styles = createBubbleStyles(theme);
  const isTraceMessage = isRuntimeTraceMessage(message);
  const senderLabel = isUser ? '你' : isTraceMessage ? '运行过程' : 'Soul';
  const avatarLabel = isUser ? '你' : isTraceMessage ? '程' : 'AI';
  const shouldRenderMarkdown = isTraceMessage || (!isUser && hasMarkdownSyntax(message.content || ''));
  const isPending = !isUser && !isTraceMessage && message.status === 'pending' && !message.content;
  const isCollapsedTrace = isTraceMessage && !isTraceExpanded;
  const traceDetail = isTraceMessage ? getRuntimeTraceDetail(message) : '';
  const attachments = isTraceMessage ? [] : (message.attachments || []);

  return (
    <View style={styles.container}>
      <View
        style={[
          styles.avatar,
          isUser ? styles.userAvatar : isTraceMessage ? styles.systemAvatar : styles.assistantAvatar,
        ]}
      >
        <Text
          style={[
            styles.avatarText,
            isUser ? styles.userAvatarText : null,
            isTraceMessage ? styles.systemAvatarText : null,
          ]}
        >
          {avatarLabel}
        </Text>
      </View>
      <View style={styles.messageMain}>
        <View style={styles.metaRow}>
          <Text
            style={[
              styles.author,
              isUser ? styles.userAuthor : null,
              isTraceMessage ? styles.systemAuthor : null,
            ]}
          >
            {senderLabel}
          </Text>
          <Text style={styles.time}>
            {dayjs(message.created_at).format('HH:mm')}
          </Text>
        </View>
        <View
          style={[
            styles.card,
            isUser ? styles.userCard : isTraceMessage ? styles.systemCard : styles.assistantCard,
          ]}
        >
          {isPending ? (
            <TypingIndicator styles={styles} />
          ) : isCollapsedTrace ? (
            <TouchableOpacity
              style={styles.traceToggle}
              activeOpacity={0.78}
              onPress={onToggleTrace}
            >
              <View style={styles.traceSummaryBody}>
                <Text style={styles.traceSummaryTitle} numberOfLines={1}>
                  {getRuntimeTraceTitle(message)}
                </Text>
                {traceDetail ? (
                  <Text style={styles.traceSummaryDetail} numberOfLines={2}>
                    {traceDetail}
                  </Text>
                ) : null}
              </View>
              <Text style={styles.traceToggleText}>展开</Text>
            </TouchableOpacity>
          ) : isUser || !shouldRenderMarkdown ? (
            <Text style={styles.messageText}>{message.content}</Text>
          ) : (
            <>
              {isTraceMessage && onToggleTrace ? (
                <View style={styles.traceExpandedHeader}>
                  <Text style={styles.traceExpandedHint}>运行过程</Text>
                  <TouchableOpacity onPress={onToggleTrace} hitSlop={{ top: 8, right: 8, bottom: 8, left: 8 }}>
                    <Text style={styles.traceToggleText}>收起</Text>
                  </TouchableOpacity>
                </View>
              ) : null}
              <Markdown style={markdownStyles(theme)}>
                {message.content || ''}
              </Markdown>
            </>
          )}
          {!isPending && attachments.length > 0 ? (
            <View style={styles.attachmentList}>
              {attachments.map((attachment, index) => (
                <ChatAttachmentCard
                  key={`${attachment.path || attachment.name}-${index}`}
                  attachment={attachment}
                  shellId={shellId}
                  onPress={onOpenAttachment}
                  theme={theme}
                />
              ))}
            </View>
          ) : null}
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
  const [sessions, setSessions] = useState([]);
  const [sessionKey, setSessionKey] = useState(null);
  const [isSessionDrawerVisible, setIsSessionDrawerVisible] = useState(false);
  const [isSessionListLoading, setIsSessionListLoading] = useState(false);
  const [isLoadingMoreSessions, setIsLoadingMoreSessions] = useState(false);
  const [sessionListError, setSessionListError] = useState(null);
  const [sessionSearchQuery, setSessionSearchQuery] = useState('');
  const [sessionOffset, setSessionOffset] = useState(0);
  const [hasMoreSessions, setHasMoreSessions] = useState(true);
  const [renameSessionTarget, setRenameSessionTarget] = useState(null);
  const [renameSessionTitle, setRenameSessionTitle] = useState('');
  const [isRenamingSession, setIsRenamingSession] = useState(false);
  const [pendingAttachments, setPendingAttachments] = useState([]);
  const [isUploadingAttachment, setIsUploadingAttachment] = useState(false);
  const [isModelPickerVisible, setIsModelPickerVisible] = useState(false);
  const [remoteInstanceModels, setRemoteInstanceModels] = useState([]);
  const [isModelListLoading, setIsModelListLoading] = useState(false);
  const [isModelSwitching, setIsModelSwitching] = useState(false);
  const [modelListError, setModelListError] = useState('');
  const [currentModelFullName, setCurrentModelFullName] = useState(null);
  const [sessionModelFullNames, setSessionModelFullNames] = useState({});
  const [pendingSessionModelOverrides, setPendingSessionModelOverrides] = useState({});
  const [imagePreview, setImagePreview] = useState(null);
  const [isAttachmentMenuVisible, setIsAttachmentMenuVisible] = useState(false);
  const [composerHeight, setComposerHeight] = useState(88);
  const [composerInputHeight, setComposerInputHeight] = useState(COMPOSER_MIN_INPUT_HEIGHT);
  const [androidKeyboardHeight, setAndroidKeyboardHeight] = useState(0);
  const [isMessageListLoading, setIsMessageListLoading] = useState(true);
  const [expandedTraceMessageIds, setExpandedTraceMessageIds] = useState([]);

  const flatListRef = useRef(null);
  const scrollToBottomControllerRef = useRef(null);
  const streamCleanupRef = useRef(null);
  const streamingMessageRef = useRef('');
  const pendingReplyRecoveryTimerRef = useRef(null);
  const runtimeTraceSnapshotsRef = useRef(new Map());
  const runtimeReasoningBuffersRef = useRef(new Map());
  const messagesRef = useRef([]);
  const sessionsRef = useRef([]);
  const remoteInstanceModelsRef = useRef([]);
  const sessionModelFullNamesRef = useRef({});
  const pendingSessionModelOverridesRef = useRef({});
  const sessionKeyRef = useRef(null);
  const isStreamingRef = useRef(false);
  const hasInitialScrollRef = useRef(false);
  const messageCountRef = useRef(0);
  const autoScrollEnabledRef = useRef(true);
  const manualScrollLockRef = useRef(false);
  const isUserDraggingRef = useRef(false);
  const drawerWidth = Math.min(Dimensions.get('window').width * 0.82, 360);
  const sessionDrawerTranslateX = useRef(new Animated.Value(-drawerWidth)).current;
  messageCountRef.current = messages.length;
  messagesRef.current = messages;
  sessionsRef.current = sessions;
  remoteInstanceModelsRef.current = remoteInstanceModels;
  sessionModelFullNamesRef.current = sessionModelFullNames;
  pendingSessionModelOverridesRef.current = pendingSessionModelOverrides;
  sessionKeyRef.current = sessionKey;
  isStreamingRef.current = isStreaming;

  if (!scrollToBottomControllerRef.current) {
    scrollToBottomControllerRef.current = createDeferredScrollToBottomController({
      getListRef: () => flatListRef,
      getMessageCount: () => messageCountRef.current,
      shouldAutoScroll: () => shouldAutoScrollMessageViewport({
        hasInitialScroll: hasInitialScrollRef.current,
        autoScrollEnabled: autoScrollEnabledRef.current,
        isStreaming: isStreamingRef.current,
      }),
    });
  }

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

  const clearRuntimeTraceState = useCallback(() => {
    runtimeTraceSnapshotsRef.current.clear();
    runtimeReasoningBuffersRef.current.clear();
    setExpandedTraceMessageIds([]);
  }, []);

  const toggleTraceMessage = useCallback((messageId) => {
    setExpandedTraceMessageIds((prev) => (
      prev.includes(messageId)
        ? prev.filter((item) => item !== messageId)
        : [...prev, messageId]
    ));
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

  const upsertRuntimeTraceMessage = useCallback((params) => {
    setMessages((prev) => {
      const existingIndex = prev.findIndex((message) => String(message.id) === params.messageId);
      const existing = existingIndex >= 0 ? prev[existingIndex] : null;

      if (existing && existing.content === params.content) {
        return prev;
      }

      const nextMessage = {
        id: params.messageId,
        content: params.content,
        role: 'system',
        created_at: existing?.created_at || params.updatedAt || new Date().toISOString(),
        updated_at: params.updatedAt || new Date().toISOString(),
      };

      if (existingIndex >= 0) {
        return prev.map((message, index) => (index === existingIndex ? nextMessage : message));
      }

      const lastMessage = prev[prev.length - 1];
      if (hasActiveAssistantTail(lastMessage)) {
        return [...prev.slice(0, -1), nextMessage, lastMessage];
      }

      return [...prev, nextMessage];
    });
  }, []);

  const syncRuntimeTraceSnapshot = useCallback((snapshot, updatedAt) => {
    upsertRuntimeTraceMessage({
      messageId: snapshot.messageId,
      content: buildRuntimeTraceMarkdown({
        statusLabel: snapshot.statusLabel,
        statusDetail: snapshot.statusDetail,
        reasoning: snapshot.reasoning,
        tools: [...snapshot.tools.values()],
      }),
      updatedAt,
    });
  }, [upsertRuntimeTraceMessage]);

  const ensureRuntimeTraceSnapshot = useCallback((payload, fallbackSessionKey) => {
    const resolvedSessionKey = payload?.sessionKey || fallbackSessionKey || sessionKeyRef.current || 'session';
    const scope = getRuntimeTraceScope(payload);
    const messageId = buildRuntimeTraceMessageId(resolvedSessionKey, scope);
    const existing = runtimeTraceSnapshotsRef.current.get(messageId);
    if (existing) {
      return existing;
    }

    const snapshot = createRuntimeTraceSnapshot(resolvedSessionKey, scope);
    runtimeTraceSnapshotsRef.current.set(snapshot.messageId, snapshot);
    return snapshot;
  }, []);

  const handleRuntimeStatusTrace = useCallback((payload, fallbackSessionKey) => {
    const phase = normalizeRuntimeTraceText(payload?.phase);
    if (phase === 'tool') {
      return;
    }

    const snapshot = ensureRuntimeTraceSnapshot(payload, fallbackSessionKey);
    snapshot.statusLabel = formatRuntimeStatusPhase(phase);
    snapshot.statusDetail = normalizeRuntimeTraceText(payload?.message);
    syncRuntimeTraceSnapshot(snapshot, getRuntimeTraceTimestamp(payload));
  }, [ensureRuntimeTraceSnapshot, syncRuntimeTraceSnapshot]);

  const handleRuntimeToolTrace = useCallback((payload, fallbackSessionKey) => {
    const snapshot = ensureRuntimeTraceSnapshot(payload, fallbackSessionKey);
    const toolName = normalizeRuntimeTraceText(payload?.toolName) || 'tool';
    const toolCallId = normalizeRuntimeTraceText(payload?.toolCallId) || toolName;
    const phase = normalizeRuntimeTraceText(payload?.phase);
    const argsSummary = normalizeRuntimeTraceText(payload?.argsSummary);
    const resultSummary = normalizeRuntimeTraceText(payload?.resultSummary);
    const isError = Boolean(payload?.isError);
    const previous = snapshot.tools.get(toolCallId);

    snapshot.tools.set(toolCallId, {
      key: toolCallId,
      toolName,
      phase,
      phaseLabel: isError && phase !== 'error'
        ? `${formatRuntimeToolPhase(phase)}（异常）`
        : formatRuntimeToolPhase(phase),
      argsSummary: argsSummary || previous?.argsSummary || '',
      resultSummary: resultSummary || previous?.resultSummary || '',
      isError: isError || previous?.isError || false,
    });

    syncRuntimeTraceSnapshot(snapshot, getRuntimeTraceTimestamp(payload));
  }, [ensureRuntimeTraceSnapshot, syncRuntimeTraceSnapshot]);

  const handleRuntimeReasoningTrace = useCallback((payload, fallbackSessionKey) => {
    const snapshot = ensureRuntimeTraceSnapshot(payload, fallbackSessionKey);
    const messageId = snapshot.messageId;
    const phase = normalizeRuntimeTraceText(payload?.phase);
    const delta = normalizeRuntimeTraceText(payload?.delta);
    const text = normalizeRuntimeTraceText(payload?.text);
    const previous = runtimeReasoningBuffersRef.current.get(messageId) || '';
    let next = previous;

    if (delta) {
      next = `${previous}${delta}`;
    } else if (text && (phase === 'final' || phase === 'end' || !previous)) {
      next = text;
    } else if (text && text.length > previous.length) {
      next = text;
    }

    runtimeReasoningBuffersRef.current.set(messageId, next);
    snapshot.reasoning = next;
    syncRuntimeTraceSnapshot(snapshot, getRuntimeTraceTimestamp(payload));
  }, [ensureRuntimeTraceSnapshot, syncRuntimeTraceSnapshot]);

  const syncSessionMessages = useCallback(async (
    targetSessionKey = sessionKeyRef.current,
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
        const mergedMessages = mergeMessagesWithRuntimeTraces(nextMessages, prev);

        if (!preservePendingTail) {
          return mergedMessages;
        }

        const lastLocalMessage = prev[prev.length - 1];
        const lastServerMessage = nextMessages[nextMessages.length - 1];
        if (!hasActiveAssistantTail(lastLocalMessage)) {
          return mergedMessages;
        }

        if (lastServerMessage?.role === 'assistant') {
          return mergedMessages;
        }

        return [...mergedMessages, lastLocalMessage];
      });
      return nextMessages;
    } catch (error) {
      console.log('Sync messages error:', error);
      return null;
    }
  }, [shellId]);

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

  const cancelPendingScrollToBottom = useCallback(() => {
    scrollToBottomControllerRef.current?.cancelPendingScrollToBottom();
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
      cancelPendingScrollToBottom();
    }
  }, [cancelPendingScrollToBottom]);

  const resetChatViewport = useCallback(() => {
    cancelPendingScrollToBottom();
    hasInitialScrollRef.current = false;
    autoScrollEnabledRef.current = true;
    manualScrollLockRef.current = false;
    isUserDraggingRef.current = false;
  }, [cancelPendingScrollToBottom]);

  const closeSessionDrawer = useCallback(() => {
    Animated.timing(sessionDrawerTranslateX, {
      toValue: -drawerWidth,
      duration: 180,
      useNativeDriver: true,
    }).start(() => {
      setIsSessionDrawerVisible(false);
    });
  }, [drawerWidth, sessionDrawerTranslateX]);

  const openSessionDrawer = useCallback(() => {
    setIsSessionDrawerVisible(true);
    sessionDrawerTranslateX.setValue(-drawerWidth);
    Animated.timing(sessionDrawerTranslateX, {
      toValue: 0,
      duration: 220,
      useNativeDriver: true,
    }).start();
  }, [drawerWidth, sessionDrawerTranslateX]);

  const closeRenameSessionModal = useCallback(() => {
    setRenameSessionTarget(null);
    setRenameSessionTitle('');
    setIsRenamingSession(false);
  }, []);

  const openRenameSessionModal = useCallback((targetSession) => {
    setRenameSessionTarget(targetSession);
    setRenameSessionTitle(targetSession?.title || getSessionTitle(targetSession));
  }, []);

  const closeModelPicker = useCallback(() => {
    setIsModelPickerVisible(false);
  }, []);

  const buildSessionModelMap = useCallback((loadedSessions = []) => {
    const next = {};
    for (const session of loadedSessions) {
      const normalizedSessionKey = String(session?.session_key || '').trim();
      const normalizedModel = resolveStoredChatModelFullName(
        remoteInstanceModelsRef.current,
        session?.model,
      );
      if (!normalizedSessionKey || !normalizedModel) {
        continue;
      }
      next[normalizedSessionKey] = normalizedModel;
    }
    return next;
  }, []);

  const rememberSessionModel = useCallback((targetSessionKey, modelFullName, options = {}) => {
    const normalizedSessionKey = String(targetSessionKey || '').trim();
    if (!normalizedSessionKey) {
      return;
    }

    const normalizedModelFullName = resolveStoredChatModelFullName(
      remoteInstanceModelsRef.current,
      modelFullName,
    );
    setSessionModelFullNames((prev) => {
      const next = { ...prev };
      if (normalizedModelFullName) {
        next[normalizedSessionKey] = normalizedModelFullName;
      } else {
        delete next[normalizedSessionKey];
      }
      return next;
    });
    setPendingSessionModelOverrides((prev) => {
      const next = { ...prev };
      if (normalizedModelFullName) {
        if (options?.preserveUntilRemoteSync) {
          next[normalizedSessionKey] = normalizedModelFullName;
        } else if (next[normalizedSessionKey] === normalizedModelFullName) {
          delete next[normalizedSessionKey];
        }
      } else {
        delete next[normalizedSessionKey];
      }
      return next;
    });
  }, []);

  const forgetSessionModel = useCallback((targetSessionKey) => {
    const normalizedSessionKey = String(targetSessionKey || '').trim();
    if (!normalizedSessionKey) {
      return;
    }

    setSessionModelFullNames((prev) => {
      if (!Object.prototype.hasOwnProperty.call(prev, normalizedSessionKey)) {
        return prev;
      }

      const next = { ...prev };
      delete next[normalizedSessionKey];
      return next;
    });
    setPendingSessionModelOverrides((prev) => {
      if (!Object.prototype.hasOwnProperty.call(prev, normalizedSessionKey)) {
        return prev;
      }

      const next = { ...prev };
      delete next[normalizedSessionKey];
      return next;
    });
  }, []);

  const getRememberedSessionModel = useCallback((targetSessionKey, models = remoteInstanceModelsRef.current) => {
    const normalizedSessionKey = String(targetSessionKey || '').trim();
    if (!normalizedSessionKey) {
      return null;
    }

    return resolveStoredChatModelFullName(models, sessionModelFullNamesRef.current[normalizedSessionKey]);
  }, []);

  const loadRemoteInstanceModels = useCallback(async (options = {}) => {
    const { force = false } = options;

    if (!shellId || (shellType && shellType !== 'openclaw')) {
      setRemoteInstanceModels([]);
      setModelListError('');
      return [];
    }

    if (isModelListLoading) {
      return remoteInstanceModels;
    }

    if (!force && remoteInstanceModels.length > 0) {
      return remoteInstanceModels;
    }

    setIsModelListLoading(true);
    setModelListError('');

    try {
      const bindings = await listInstanceModels(shellId);
      const nextModels = bindings.filter((item) => item.fullName);
      const fallbackModel = resolveDefaultChatModelBinding(nextModels)?.fullName || shell?.model_name || null;
      const rememberedModel = getRememberedSessionModel(sessionKeyRef.current, nextModels);

      setRemoteInstanceModels(nextModels);
      setCurrentModelFullName((previous) => {
        const resolvedPrevious = resolveStoredChatModelFullName(nextModels, previous);
        const resolvedShellModel = resolveStoredChatModelFullName(nextModels, shell?.model_name);
        const resolvedFallback = resolveStoredChatModelFullName(nextModels, fallbackModel);

        if (rememberedModel) {
          return rememberedModel;
        }
        if (resolvedPrevious) {
          return resolvedPrevious;
        }
        if (resolvedShellModel) {
          return resolvedShellModel;
        }
        return resolvedFallback;
      });
      return nextModels;
    } catch (error) {
      setRemoteInstanceModels([]);
      setModelListError(error.message || '加载模型失败');
      return [];
    } finally {
      setIsModelListLoading(false);
    }
  }, [
    isModelListLoading,
    remoteInstanceModels,
    getRememberedSessionModel,
    shell?.model_name,
    shellId,
    shellType,
  ]);

  const handleOpenModelPicker = useCallback(() => {
    setIsAttachmentMenuVisible(false);
    setIsModelPickerVisible(true);
    void loadRemoteInstanceModels({ force: Boolean(modelListError) });
  }, [loadRemoteInstanceModels, modelListError]);

  const openFileBrowser = useCallback(() => {
    const params = {
      shellId,
      shellName,
      initialPath: '',
    };

    if (typeof navigation.push === 'function') {
      navigation.push('FileBrowser', params);
      return;
    }

    navigation.navigate('FileBrowser', params);
  }, [navigation, shellId, shellName]);

  const handleGoBack = useCallback(() => {
    if (navigation.canGoBack()) {
      navigation.goBack();
      return;
    }
    navigation.navigate('Main');
  }, [navigation]);

  useEffect(() => {
    setIsModelPickerVisible(false);
    setRemoteInstanceModels([]);
    setModelListError('');
    setCurrentModelFullName(null);
    setIsModelListLoading(false);
    setIsModelSwitching(false);
    setSessionModelFullNames({});
    setPendingSessionModelOverrides({});
  }, [shellId]);

  // 加载 Shell 详情
  useEffect(() => {
    async function loadShell() {
      try {
        const data = shellType === 'openclaw'
          ? await getOpenClawInstance(shellId)
          : await getShell(shellId);
        setShell(data);
        setCurrentModelFullName((previous) => previous || data?.model_name || null);
      } catch (error) {
        console.log('Load shell error:', error);
      }
    }
    loadShell();
  }, [shellId, shellType]);

  // 清理 SSE 连接
  useEffect(() => {
    return () => {
      cleanupStream();
      clearPendingReplyRecovery();
    };
  }, [cleanupStream, clearPendingReplyRecovery]);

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
          onStatus: (payload) => {
            schedulePendingReplyRecovery(targetSessionKey);
            handleRuntimeStatusTrace(payload, targetSessionKey);
          },
          onTool: (payload) => {
            schedulePendingReplyRecovery(targetSessionKey);
            handleRuntimeToolTrace(payload, targetSessionKey);
          },
          onReasoning: (payload) => {
            schedulePendingReplyRecovery(targetSessionKey);
            handleRuntimeReasoningTrace(payload, targetSessionKey);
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
            setSessions((prev) => {
              const existing = prev.find((session) => session.session_key === resolvedSessionKey);
              if (!existing) {
                return prev;
              }

              return [
                {
                  ...existing,
                  message_count: existing.message_count + 1,
                  last_message_at: new Date().toISOString(),
                },
                ...prev.filter((session) => session.session_key !== resolvedSessionKey),
              ];
            });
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
    handleRuntimeReasoningTrace,
    handleRuntimeStatusTrace,
    handleRuntimeToolTrace,
    schedulePendingReplyRecovery,
    shellId,
    syncSessionMessages,
    updateLastAssistantMessage,
  ]);

  const startNewSession = useCallback((options = {}) => {
    const { closeDrawer = true } = options;

    cleanupStream();
    clearPendingReplyRecovery();
    clearRuntimeTraceState();
    resetChatViewport();
    streamingMessageRef.current = '';
    sessionKeyRef.current = null;
    setSessionKey(null);
    setCurrentModelFullName(null);
    setMessages([]);
    setInputText('');
    setPendingAttachments([]);
    setIsStreaming(false);
    setIsLoading(false);
    setIsMessageListLoading(false);

    if (closeDrawer) {
      closeSessionDrawer();
    }
  }, [
    cleanupStream,
    clearPendingReplyRecovery,
    clearRuntimeTraceState,
    closeSessionDrawer,
    resetChatViewport,
  ]);

  const activateSession = useCallback(async (targetSessionKey, options = {}) => {
    const { closeDrawer = true } = options;

    if (!targetSessionKey) {
      startNewSession({ closeDrawer });
      return;
    }

    cleanupStream();
    clearPendingReplyRecovery();
    clearRuntimeTraceState();
    resetChatViewport();
    streamingMessageRef.current = '';
    setIsStreaming(false);
    setIsLoading(false);
    sessionKeyRef.current = targetSessionKey;
    setSessionKey(targetSessionKey);
    setCurrentModelFullName(getRememberedSessionModel(targetSessionKey));
    setMessages([]);
    setInputText('');
    setPendingAttachments([]);
    setIsMessageListLoading(true);

    if (closeDrawer) {
      closeSessionDrawer();
    }

    try {
      const messagesData = await listChatMessages({
        instance_id: shellId,
        session_key: targetSessionKey,
        limit: 50,
      });

      setMessages(messagesData.map(normalizeChatMessage));
      setIsMessageListLoading(false);
      await openChatStream(targetSessionKey);
    } catch (error) {
      console.log('Activate session error:', error);
      Toast.show({
        type: 'error',
        text1: '加载会话失败',
        text2: error.message || '无法获取聊天记录',
      });
    } finally {
      setIsMessageListLoading(false);
    }
  }, [
    cleanupStream,
    clearPendingReplyRecovery,
    clearRuntimeTraceState,
    closeSessionDrawer,
    openChatStream,
    resetChatViewport,
    shellId,
    startNewSession,
    getRememberedSessionModel,
  ]);

  const refreshSessions = useCallback(async (options = {}) => {
    const {
      showLoading = false,
      selectLatest = false,
      append = false,
      offset = 0,
    } = options;

    if (showLoading) {
      setIsSessionListLoading(true);
    }
    if (append) {
      setIsLoadingMoreSessions(true);
    }
    setSessionListError(null);

    try {
      const nextSessions = await listChatSessions({
        instance_id: shellId,
        limit: SESSION_PAGE_SIZE,
        offset,
      });

      const resolvedSessions = append
        ? appendSessionsByKey(sessionsRef.current, nextSessions)
        : nextSessions;

      const nextSessionModelFullNames = buildSessionModelMap(resolvedSessions);
      const nextPendingOverrides = { ...pendingSessionModelOverridesRef.current };
      for (const [targetSessionKey, overrideModel] of Object.entries(nextPendingOverrides)) {
        const remoteModel = resolveStoredChatModelFullName(
          remoteInstanceModelsRef.current,
          nextSessionModelFullNames[targetSessionKey],
        );
        if (remoteModel === overrideModel) {
          delete nextPendingOverrides[targetSessionKey];
          continue;
        }
        nextSessionModelFullNames[targetSessionKey] = overrideModel;
      }

      setSessions(resolvedSessions);
      setSessionModelFullNames(nextSessionModelFullNames);
      setPendingSessionModelOverrides(nextPendingOverrides);
      if (sessionKeyRef.current) {
        setCurrentModelFullName(
          resolveStoredChatModelFullName(
            remoteInstanceModelsRef.current,
            nextSessionModelFullNames[sessionKeyRef.current],
          ),
        );
      }
      setSessionOffset(offset + nextSessions.length);
      setHasMoreSessions(nextSessions.length === SESSION_PAGE_SIZE);

      if (!append) {
        if (selectLatest) {
          if (resolvedSessions.length > 0) {
            await activateSession(resolvedSessions[0].session_key, { closeDrawer: false });
          } else {
            startNewSession({ closeDrawer: false });
          }
        } else if (
          sessionKeyRef.current &&
          !resolvedSessions.some((session) => session.session_key === sessionKeyRef.current)
        ) {
          if (resolvedSessions.length > 0) {
            await activateSession(resolvedSessions[0].session_key, { closeDrawer: false });
          } else {
            startNewSession({ closeDrawer: false });
          }
        }
      }

      return resolvedSessions;
    } catch (error) {
      console.log('Refresh sessions error:', error);
      setSessionListError(error.message || '加载会话失败');
      if (showLoading || append) {
        Toast.show({
          type: 'error',
          text1: append ? '加载更多失败' : '加载会话失败',
          text2: error.message || '请稍后重试',
        });
      }
      return append ? sessionsRef.current : [];
    } finally {
      if (showLoading) {
        setIsSessionListLoading(false);
      }
      if (append) {
        setIsLoadingMoreSessions(false);
      }
    }
  }, [
    activateSession,
    buildSessionModelMap,
    shellId,
    startNewSession,
  ]);

  // 加载会话和初始消息
  useEffect(() => {
    void refreshSessions({ showLoading: true, selectLatest: true });
  }, [refreshSessions]);

  const loadMoreSessions = useCallback(async () => {
    if (isSessionListLoading || isLoadingMoreSessions || !hasMoreSessions) {
      return;
    }

    await refreshSessions({
      append: true,
      offset: sessionOffset,
    });
  }, [
    hasMoreSessions,
    isLoadingMoreSessions,
    isSessionListLoading,
    refreshSessions,
    sessionOffset,
  ]);

  const handleSelectModel = useCallback(async (modelFullName) => {
    const normalizedModelFullName = resolveStoredChatModelFullName(
      remoteInstanceModelsRef.current,
      modelFullName,
    );
    if (!normalizedModelFullName || isModelSwitching) {
      return;
    }

    const selectedModel = findChatModelBindingByTarget(remoteInstanceModels, normalizedModelFullName);
    const previousSessionKey = sessionKeyRef.current;
    const previousModelFullName = resolveStoredChatModelFullName(
      remoteInstanceModelsRef.current,
      currentModelFullName,
    );

    setIsModelPickerVisible(false);

    if (previousModelFullName === normalizedModelFullName) {
      Toast.show({
        type: 'success',
        text1: '模型已切换',
        text2: selectedModel ? getChatModelDisplayName(selectedModel) : normalizedModelFullName,
      });
      return;
    }

    const activeSessionKey = previousSessionKey || createClientSessionKey();
    if (!previousSessionKey) {
      sessionKeyRef.current = activeSessionKey;
      setSessionKey(activeSessionKey);
    }

    setIsModelSwitching(true);

    try {
      const updateResult = await updateChatSession(shellId, activeSessionKey, {
        model: normalizedModelFullName,
      });

      const resolvedSessionKey = updateResult?.session_key || activeSessionKey;
      const resolvedModel = resolveStoredChatModelFullName(
        remoteInstanceModelsRef.current,
        updateResult?.model || normalizedModelFullName,
      );
      sessionKeyRef.current = resolvedSessionKey;
      setSessionKey(resolvedSessionKey);

      rememberSessionModel(resolvedSessionKey, resolvedModel, {
        preserveUntilRemoteSync: true,
      });
      setCurrentModelFullName(resolvedModel);
      void refreshSessions({ showLoading: false });

      Toast.show({
        type: 'success',
        text1: '模型已切换',
        text2: selectedModel ? getChatModelDisplayName(selectedModel) : normalizedModelFullName,
      });
    } catch (error) {
      if (!previousSessionKey) {
        sessionKeyRef.current = null;
        setSessionKey(null);
      } else {
        sessionKeyRef.current = previousSessionKey;
        setSessionKey(previousSessionKey);
      }

      setCurrentModelFullName(previousModelFullName || null);
      Toast.show({
        type: 'error',
        text1: '切换模型失败',
        text2: error.message || '请稍后重试',
      });
    } finally {
      setIsModelSwitching(false);
    }
  }, [
    currentModelFullName,
    isModelSwitching,
    refreshSessions,
    remoteInstanceModels,
    rememberSessionModel,
    shellId,
  ]);

  const upsertSessionPreview = useCallback((targetSessionKey, contentPreview) => {
    setSessions((prev) => {
      const existing = prev.find((session) => session.session_key === targetSessionKey);
      const nextSession = {
        session_key: targetSessionKey,
        instance_id: shellId,
        message_count: (existing?.message_count || 0) + 1,
        last_message_at: new Date().toISOString(),
        first_message: existing?.first_message || (contentPreview ? contentPreview.slice(0, 60) : null),
        title: existing?.title || null,
        total_tokens: existing?.total_tokens || 0,
      };

      return [nextSession, ...prev.filter((session) => session.session_key !== targetSessionKey)];
    });
  }, [shellId]);

  const handleDeleteSession = useCallback((targetSession) => {
    Alert.alert(
      '删除会话',
      `确定删除“${getSessionTitle(targetSession)}”吗？`,
      [
        { text: '取消', style: 'cancel' },
        {
          text: '删除',
          style: 'destructive',
          onPress: async () => {
            try {
              await deleteChatSession(shellId, targetSession.session_key);
              setSessions((prev) => prev.filter((session) => session.session_key !== targetSession.session_key));
              forgetSessionModel(targetSession.session_key);

              if (sessionKey === targetSession.session_key) {
                const nextSessions = await refreshSessions({ showLoading: false });
                if (nextSessions.length === 0) {
                  startNewSession({ closeDrawer: false });
                }
              }

              Toast.show({
                type: 'success',
                text1: '会话已删除',
              });
            } catch (error) {
              Toast.show({
                type: 'error',
                text1: '删除失败',
                text2: error.message || '请稍后重试',
              });
            }
          },
        },
      ]
    );
  }, [forgetSessionModel, refreshSessions, sessionKey, shellId, startNewSession]);

  const handleRenameSession = useCallback(async () => {
    const nextTitle = renameSessionTitle.trim();
    if (!renameSessionTarget?.session_key) {
      return;
    }

    if (!nextTitle) {
      Toast.show({
        type: 'error',
        text1: '标题不能为空',
      });
      return;
    }

    setIsRenamingSession(true);

    try {
      await updateChatSessionTitle(shellId, renameSessionTarget.session_key, nextTitle);
      setSessions((prev) => prev.map((session) => (
        session.session_key === renameSessionTarget.session_key
          ? { ...session, title: nextTitle }
          : session
      )));
      closeRenameSessionModal();
      Toast.show({
        type: 'success',
        text1: '会话标题已更新',
      });
    } catch (error) {
      setIsRenamingSession(false);
      Toast.show({
        type: 'error',
        text1: '修改失败',
        text2: error.message || '请稍后重试',
      });
    }
  }, [
    closeRenameSessionModal,
    renameSessionTarget,
    renameSessionTitle,
    shellId,
  ]);

  const addUploadedAttachments = useCallback((attachments) => {
    setPendingAttachments((prev) => [...prev, ...attachments]);
  }, []);

  const uploadAttachmentCandidates = useCallback(async (items) => {
    if (!items.length) {
      return;
    }

    setIsUploadingAttachment(true);

    try {
      const uploadedAttachments = [];

      for (const item of items) {
        try {
          const isImage = item.mimeType?.startsWith('image/');
          const size = item.size || 0;
          const maxSize = isImage ? MAX_IMAGE_ATTACHMENT_SIZE : MAX_FILE_ATTACHMENT_SIZE;

          if (size > maxSize) {
            Toast.show({
              type: 'error',
              text1: isImage ? '图片过大' : '文件过大',
              text2: isImage ? '图片大小不能超过 5MB' : '文件大小不能超过 20MB',
            });
            continue;
          }

          if (!item.sourceUri) {
            Toast.show({
              type: 'error',
              text1: '文件读取失败',
              text2: `${item.name || '附件'} 缺少可读取路径`,
            });
            continue;
          }

          const uploadPath = buildAttachmentUploadPath(item.name);
          await uploadShellFile(shellId, uploadPath, item.sourceUri, {
            contentType: item.mimeType || 'application/octet-stream',
          });

          uploadedAttachments.push({
            type: isImage ? 'image' : 'file',
            path: uploadPath,
            name: item.name,
            size,
            mime_type: item.mimeType || null,
            preview_uri: item.previewUri || item.sourceUri,
          });
        } catch (error) {
          Toast.show({
            type: 'error',
            text1: '上传失败',
            text2: `${item.name || '附件'} 上传失败`,
          });
        }
      }

      addUploadedAttachments(uploadedAttachments);
    } finally {
      setIsUploadingAttachment(false);
    }
  }, [addUploadedAttachments, shellId]);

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
          previewUri: asset.uri,
          name: asset.fileName || `image-${Date.now()}.jpg`,
          size: asset.fileSize || 0,
          mimeType: asset.type || 'image/jpeg',
        }));

      await uploadAttachmentCandidates(imageItems);
    } catch (error) {
      Toast.show({
        type: 'error',
        text1: '导入图片失败',
        text2: error.message || '请稍后重试',
      });
    }
  }, [uploadAttachmentCandidates]);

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

      const documentItems = (result.assets || []).map((file) => ({
        sourceUri: file.uri,
        previewUri: null,
        name: file.name || `file-${Date.now()}`,
        size: file.size || 0,
        mimeType: file.mimeType || 'application/octet-stream',
      }));

      await uploadAttachmentCandidates(documentItems);
    } catch (error) {
      Toast.show({
        type: 'error',
        text1: '导入文件失败',
        text2: error.message || '请稍后重试',
      });
    }
  }, [uploadAttachmentCandidates]);

  const handlePasteImage = useCallback(async () => {
    try {
      const hasImage = await Clipboard.hasImageAsync();
      if (!hasImage) {
        Toast.show({
          type: 'info',
          text1: '剪贴板没有图片',
        });
        return;
      }

      const clipboardImage = await Clipboard.getImageAsync({ format: 'png' });
      if (!clipboardImage?.data) {
        Toast.show({
          type: 'error',
          text1: '读取剪贴板失败',
        });
        return;
      }

      const base64Payload = clipboardImage.data.split(',')[1] || '';
      const estimatedSize = Math.floor((base64Payload.length * 3) / 4);

      await uploadAttachmentCandidates([
        {
          sourceUri: clipboardImage.data,
          previewUri: clipboardImage.data,
          name: `clipboard-${Date.now()}.png`,
          size: estimatedSize,
          mimeType: 'image/png',
        },
      ]);
    } catch (error) {
      Toast.show({
        type: 'error',
        text1: '粘贴图片失败',
        text2: error.message || '当前设备不支持从剪贴板读取图片',
      });
    }
  }, [uploadAttachmentCandidates]);

  const handleRemovePendingAttachment = useCallback((index) => {
    setPendingAttachments((prev) => prev.filter((_, itemIndex) => itemIndex !== index));
  }, []);

  const handleOpenAttachment = useCallback(async (attachment, resolvedImageSource) => {
    if (isImageAttachment(attachment)) {
      if (resolvedImageSource?.uri) {
        setImagePreview({
          name: attachment.name,
          source: resolvedImageSource,
        });
        return;
      }

      try {
        const remoteSource = await getFileDownloadUrl(shellId, attachment.path);
        setImagePreview({
          name: attachment.name,
          source: {
            uri: remoteSource.url,
            headers: remoteSource.headers,
          },
        });
      } catch (error) {
        Toast.show({
          type: 'error',
          text1: '预览失败',
          text2: error.message || '无法加载图片',
        });
      }
      return;
    }

    const params = {
      shellId,
      filePath: attachment.path,
      fileName: attachment.name,
      fileSize: attachment.size,
    };

    if (typeof navigation.push === 'function') {
      navigation.push('FileViewer', params);
      return;
    }

    navigation.navigate('FileViewer', params);
  }, [navigation, shellId]);

  // 发送消息
  const handleSend = useCallback(async () => {
    if ((!inputText.trim() && pendingAttachments.length === 0) || isStreaming || isUploadingAttachment) return;

    if (isMessageListLoading) {
      Toast.show({
        type: 'info',
        text1: '会话切换中',
        text2: '请等待历史消息加载完成后再发送',
      });
      return;
    }

    if (shellType && shellType !== 'openclaw') {
      Toast.show({
        type: 'error',
        text1: '暂不支持聊天',
        text2: '移动端当前仅支持 OpenClaw 实例聊天',
      });
      return;
    }

    if (pendingAttachments.some(isImageAttachment) && !currentModelSupportsImages) {
      Toast.show({
        type: 'error',
        text1: '当前模型不支持图片',
        text2: `${currentModelLabel} 仅支持文本输入，请移除图片或切换模型`,
      });
      return;
    }

    const userMessage = inputText.trim();
    const attachments = [...pendingAttachments];
    const attachmentPayload = attachments.map(({ preview_uri, ...attachment }) => attachment);
    const outboundContent = userMessage || '（发送了附件）';
    setInputText('');
    setPendingAttachments([]);
    autoScrollEnabledRef.current = true;
    manualScrollLockRef.current = false;
    clearPendingReplyRecovery();

    // 添加用户消息到列表
    const optimisticUserMessageId = `user-${Date.now()}`;
    const newUserMessage = {
      id: optimisticUserMessageId,
      content: outboundContent,
      role: 'user',
      created_at: new Date().toISOString(),
      attachments,
    };

    setMessages(prev => [...prev, newUserMessage]);
    setIsLoading(true);
    streamingMessageRef.current = '';

    try {
      const currentSessionKey = sessionKeyRef.current;
      const activeSessionKey = currentSessionKey || createClientSessionKey();
      if (!currentSessionKey) {
        sessionKeyRef.current = activeSessionKey;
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
        message: outboundContent,
        session_key: activeSessionKey,
        reasoning_level: DEFAULT_CHAT_REASONING_LEVEL,
        verbose_level: DEFAULT_CHAT_VERBOSE_LEVEL,
        attachments: attachmentPayload,
      });

      const resolvedSessionKey = sendResult.session_key || activeSessionKey;
      sessionKeyRef.current = resolvedSessionKey;
      setSessionKey(resolvedSessionKey);
      upsertSessionPreview(resolvedSessionKey, outboundContent);
      setIsLoading(false);
      schedulePendingReplyRecovery(resolvedSessionKey);

    } catch (error) {
      cleanupStream();
      clearPendingReplyRecovery();
      setIsLoading(false);
      setIsStreaming(false);
      setMessages((prev) => prev.filter((message) => message.id !== optimisticUserMessageId));
      setInputText(userMessage);
      setPendingAttachments(attachments);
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
    isUploadingAttachment,
    currentModelLabel,
    currentModelSupportsImages,
    openChatStream,
    pendingAttachments,
    schedulePendingReplyRecovery,
    shellId,
    shellType,
    isMessageListLoading,
    upsertSessionPreview,
    updateLastAssistantMessage,
  ]);

  // 滚动到底部
  const scrollToBottom = useCallback((animated = true) => {
    scrollToBottomControllerRef.current?.scrollToBottom(animated);
  }, []);

  // 消息变化时滚动到底部
  useEffect(() => {
    if (messages.length === 0) {
      cancelPendingScrollToBottom();
      hasInitialScrollRef.current = false;
      autoScrollEnabledRef.current = true;
      manualScrollLockRef.current = false;
      return;
    }

    const shouldAnimate = hasInitialScrollRef.current;
    if (shouldAutoScrollMessageViewport({
      hasInitialScroll: hasInitialScrollRef.current,
      autoScrollEnabled: autoScrollEnabledRef.current,
      isStreaming,
    })) {
      InteractionManager.runAfterInteractions(() => {
        scrollToBottom(shouldAnimate);
        hasInitialScrollRef.current = true;
      });
      return;
    }

    hasInitialScrollRef.current = true;
  }, [cancelPendingScrollToBottom, messages.length, scrollToBottom]);

  useEffect(() => {
    if (Platform.OS !== 'android') {
      return undefined;
    }

    const syncViewportAfterKeyboard = () => {
      if (shouldAutoScrollMessageViewport({
        hasInitialScroll: hasInitialScrollRef.current,
        autoScrollEnabled: autoScrollEnabledRef.current,
        isStreaming,
      })) {
        InteractionManager.runAfterInteractions(() => {
          scrollToBottom(false);
        });
      }
    };

    const handleKeyboardDidShow = (event) => {
      const frameHeight = Math.max(
        0,
        Math.round((event?.endCoordinates?.height || 0) - insets.bottom)
      );
      const screenHeight = Dimensions.get('screen').height;
      const occludedHeight = typeof event?.endCoordinates?.screenY === 'number'
        ? Math.max(0, Math.round(screenHeight - event.endCoordinates.screenY))
        : 0;

      setAndroidKeyboardHeight(Math.max(frameHeight, occludedHeight));
      syncViewportAfterKeyboard();
    };

    const handleKeyboardDidHide = () => {
      setAndroidKeyboardHeight(0);
      syncViewportAfterKeyboard();
    };

    const showSubscription = Keyboard.addListener('keyboardDidShow', handleKeyboardDidShow);
    const hideSubscription = Keyboard.addListener('keyboardDidHide', handleKeyboardDidHide);

    return () => {
      showSubscription.remove();
      hideSubscription.remove();
    };
  }, [insets.bottom, scrollToBottom]);

  const styles = createStyles(theme);
  const headerStatus = getHeaderStatus(shell, shellType);
  const currentSession = sessions.find((session) => session.session_key === sessionKey) || null;
  const currentSessionTitle = getSessionTitle(currentSession);
  const filteredSessions = sessions.filter((session) => matchesSessionQuery(session, sessionSearchQuery));
  const currentModelBinding = findChatModelBinding(remoteInstanceModels, currentModelFullName)
    || resolveDefaultChatModelBinding(remoteInstanceModels);
  const sortedRemoteInstanceModels = sortChatModelBindings(remoteInstanceModels, currentModelFullName);
  const currentModelSupportsImages = modelSupportsImageInput(currentModelBinding);
  const currentModelLabel = currentModelBinding
    ? getChatModelDisplayName(currentModelBinding)
    : currentModelFullName
      ? String(currentModelFullName).split('/').pop()
      : modelListError
        ? '服务端默认'
        : '服务端默认';
  const androidKeyboardOffset = Platform.OS === 'android'
    ? androidKeyboardHeight
    : 0;

  const renderPendingAttachment = (attachment, index) => (
    <View
      key={`${attachment.path || attachment.name}-${index}`}
      style={styles.pendingAttachmentCard}
    >
      {isImageAttachment(attachment) && attachment.preview_uri ? (
        <Image
          source={{ uri: attachment.preview_uri }}
          style={styles.pendingAttachmentImage}
          resizeMode="cover"
        />
      ) : (
        <View style={styles.pendingAttachmentIconWrap}>
          <Text style={styles.pendingAttachmentIcon}>{getFileIcon(attachment.name, false)}</Text>
        </View>
      )}
      <View style={styles.pendingAttachmentInfo}>
        <Text style={styles.pendingAttachmentName} numberOfLines={1}>
          {attachment.name}
        </Text>
        <Text style={styles.pendingAttachmentMeta} numberOfLines={1}>
          {isImageAttachment(attachment) ? '图片' : '文件'}
          {attachment.size ? ` · ${formatFileSize(attachment.size)}` : ''}
        </Text>
      </View>
      <TouchableOpacity
        style={styles.pendingAttachmentRemove}
        onPress={() => handleRemovePendingAttachment(index)}
      >
        <Text style={styles.pendingAttachmentRemoveText}>✕</Text>
      </TouchableOpacity>
    </View>
  );

  const renderSessionItem = ({ item }) => {
    const isActive = item.session_key === sessionKey;

    return (
      <View style={[styles.sessionItem, isActive && styles.sessionItemActive]}>
        <TouchableOpacity
          style={styles.sessionItemMain}
          onPress={() => activateSession(item.session_key)}
          activeOpacity={0.72}
        >
          <View style={styles.sessionItemContent}>
            <Text style={styles.sessionItemTitle} numberOfLines={1}>
              {getSessionTitle(item)}
            </Text>
            <Text style={styles.sessionItemMeta} numberOfLines={1}>
              {formatSessionTime(item.last_message_at) || '暂无时间'}
              {item.message_count ? ` · ${item.message_count} 条消息` : ''}
            </Text>
          </View>
        </TouchableOpacity>
        <View style={styles.sessionActions}>
          <TouchableOpacity
            style={styles.sessionActionButton}
            onPress={() => openRenameSessionModal(item)}
            hitSlop={{ top: 10, left: 10, right: 10, bottom: 10 }}
          >
            <Text style={styles.sessionActionText}>✏️</Text>
          </TouchableOpacity>
          <TouchableOpacity
            style={styles.sessionActionButton}
            onPress={() => handleDeleteSession(item)}
            hitSlop={{ top: 10, left: 10, right: 10, bottom: 10 }}
          >
            <Text style={styles.sessionActionText}>🗑️</Text>
          </TouchableOpacity>
        </View>
      </View>
    );
  };

  const renderSessionFooter = () => {
    if (isLoadingMoreSessions) {
      return (
        <View style={styles.sessionFooter}>
          <ActivityIndicator size="small" color={theme.colors.primary} />
          <Text style={styles.sessionFooterText}>加载更多会话中...</Text>
        </View>
      );
    }

    if (hasMoreSessions) {
      return (
        <View style={styles.sessionFooter}>
          <PillButton
            label="加载更多历史会话"
            onPress={() => void loadMoreSessions()}
            theme={theme}
          />
        </View>
      );
    }

    if (sessions.length > 0) {
      return (
        <View style={styles.sessionFooter}>
          <Text style={styles.sessionFooterText}>历史会话已全部加载</Text>
        </View>
      );
    }

    return null;
  };

  const renderMessageListEmpty = () => (
    <View style={styles.emptyMessages}>
      {isMessageListLoading ? (
        <>
          <ActivityIndicator size="small" color={theme.colors.primary} />
          <Text style={styles.emptyMessagesTitle}>加载会话中...</Text>
        </>
      ) : (
        <>
          <Text style={styles.emptyMessagesIcon}>💬</Text>
          <Text style={styles.emptyMessagesTitle}>新会话已创建</Text>
          <Text style={styles.emptyMessagesSubtitle}>
            发送一条消息，或先导入图片和文件
          </Text>
        </>
      )}
    </View>
  );

  const isComposerExpanded = composerInputHeight > COMPOSER_MIN_INPUT_HEIGHT + 4;

  const handleInputTextChange = useCallback((text) => {
    setInputText(text);

    if (!text) {
      setComposerInputHeight(COMPOSER_MIN_INPUT_HEIGHT);
    }
  }, []);

  const handleInputContentSizeChange = useCallback((event) => {
    const contentHeight = event?.nativeEvent?.contentSize?.height;
    if (typeof contentHeight !== 'number') {
      return;
    }

    const nextHeight = Math.max(
      COMPOSER_MIN_INPUT_HEIGHT,
      Math.min(COMPOSER_MAX_INPUT_HEIGHT, Math.ceil(contentHeight))
    );

    setComposerInputHeight((currentHeight) => (
      Math.abs(currentHeight - nextHeight) > 1 ? nextHeight : currentHeight
    ));
  }, []);

  // 渲染输入区域
  const renderInput = () => (
    <View
      style={[
        styles.inputShell,
        {
          paddingBottom: Math.max(insets.bottom, theme.spacing.sm),
        },
      ]}
      onLayout={(event) => {
        setComposerHeight(event.nativeEvent.layout.height);
      }}
    >
      {isAttachmentMenuVisible ? (
        <View style={styles.composerToolbar}>
          <PillButton
            icon="🖼️"
            label="图片"
            onPress={() => { handlePickImages(); setIsAttachmentMenuVisible(false); }}
            disabled={isUploadingAttachment || isStreaming || !currentModelSupportsImages}
            theme={theme}
            size="sm"
          />
          <PillButton
            icon="📎"
            label="文件"
            onPress={() => { handlePickDocuments(); setIsAttachmentMenuVisible(false); }}
            disabled={isUploadingAttachment || isStreaming}
            theme={theme}
            size="sm"
          />
          <PillButton
            icon="🤖"
            label="模型"
            onPress={handleOpenModelPicker}
            disabled={isStreaming || isModelSwitching}
            theme={theme}
            size="sm"
          />
          {isUploadingAttachment ? (
            <View style={styles.toolStatus}>
              <ActivityIndicator size="small" color={theme.colors.primary} />
              <Text style={styles.toolStatusText}>上传中...</Text>
            </View>
          ) : !currentModelSupportsImages ? (
            <View style={styles.toolStatus}>
              <Text style={[styles.toolStatusText, styles.toolStatusTextStandalone]} numberOfLines={1}>
                {`${currentModelLabel} 不支持图片`}
              </Text>
            </View>
          ) : (
            <View style={styles.toolStatus}>
              <Text style={[styles.toolStatusText, styles.toolStatusTextStandalone]} numberOfLines={1}>
                {`当前模型：${currentModelLabel}`}
              </Text>
            </View>
          )}
        </View>
      ) : null}
      {pendingAttachments.length > 0 ? (
        <ScrollView
          horizontal
          showsHorizontalScrollIndicator={false}
          contentContainerStyle={styles.pendingAttachmentsRow}
        >
          {pendingAttachments.map(renderPendingAttachment)}
        </ScrollView>
      ) : null}
      <View style={styles.inputContainer}>
        <TouchableOpacity
          style={styles.attachButton}
          onPress={() => setIsAttachmentMenuVisible(!isAttachmentMenuVisible)}
        >
          <Text style={styles.attachButtonText}>+</Text>
        </TouchableOpacity>
        <TextInput
          style={[
            styles.input,
            { height: composerInputHeight },
            isComposerExpanded ? styles.inputExpanded : styles.inputSingleLine,
          ]}
          value={inputText}
          onChangeText={handleInputTextChange}
          onContentSizeChange={handleInputContentSizeChange}
          onFocus={() => scrollToBottom(false)}
          placeholder={pendingAttachments.length > 0 ? '输入说明或直接发送附件...' : '输入消息...'}
          placeholderTextColor={theme.colors.textTertiary}
          multiline
          maxLength={4000}
          editable={!isStreaming && !isUploadingAttachment}
          textAlignVertical={Platform.OS === 'android' ? (isComposerExpanded ? 'top' : 'center') : undefined}
          blurOnSubmit={false}
        />
        <TouchableOpacity
          style={[
            styles.sendButton,
            ((!inputText.trim() && pendingAttachments.length === 0) || isStreaming || isUploadingAttachment) && styles.sendButtonDisabled,
          ]}
          onPress={handleSend}
          disabled={(!inputText.trim() && pendingAttachments.length === 0) || isStreaming || isUploadingAttachment}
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

  const renderSessionDrawer = () => (
    <Modal
      transparent
      visible={isSessionDrawerVisible}
      animationType="none"
      onRequestClose={closeSessionDrawer}
    >
      <View style={[styles.drawerModal, styles.sessionDrawerModal]}>
        <Pressable style={styles.drawerOverlay} onPress={closeSessionDrawer} />
        <Animated.View
          style={[
            styles.sessionDrawerPanel,
            {
              width: drawerWidth,
              backgroundColor: theme.colors.surface,
              borderRightColor: theme.colors.border,
              transform: [{ translateX: sessionDrawerTranslateX }],
            },
          ]}
        >
          <SafeAreaView edges={['top']} style={styles.drawerSafeArea}>
            <View style={styles.drawerHeader}>
              <View style={styles.drawerHeaderText}>
                <Text style={styles.drawerTitle}>聊天会话</Text>
                <Text style={styles.drawerPath} numberOfLines={2}>
                  {currentSessionTitle}
                </Text>
              </View>
              <IconButton
                icon="✕"
                onPress={closeSessionDrawer}
                theme={theme}
                size={32}
                iconStyle={styles.drawerCloseIcon}
              />
            </View>

            <View style={styles.sessionToolbar}>
              <PillButton
                label="+ 新建会话"
                onPress={() => startNewSession()}
                theme={theme}
                variant="primary"
                fullWidth
              />
              <PillButton
                label="刷新"
                onPress={() => void refreshSessions({ showLoading: true })}
                theme={theme}
              />
            </View>

            <View style={styles.sessionSearchWrap}>
              <TextInput
                style={styles.sessionSearchInput}
                value={sessionSearchQuery}
                onChangeText={setSessionSearchQuery}
                placeholder="搜索已加载会话标题或 session_key"
                placeholderTextColor={theme.colors.textTertiary}
                returnKeyType="search"
              />
              <Text style={styles.sessionSearchMeta}>
                已加载 {sessions.length} 条
                {sessionSearchQuery.trim() ? ` · 命中 ${filteredSessions.length} 条` : ''}
              </Text>
            </View>

            {isSessionListLoading ? (
              <View style={styles.drawerLoading}>
                <ActivityIndicator size="large" color={theme.colors.primary} />
                <Text style={styles.drawerLoadingText}>加载会话中...</Text>
              </View>
            ) : sessionListError ? (
              <View style={styles.drawerError}>
                <Text style={styles.drawerErrorText}>{sessionListError}</Text>
                <PillButton
                  label="重试"
                  onPress={() => void refreshSessions({ showLoading: true })}
                  theme={theme}
                  variant="primary"
                />
              </View>
            ) : (
              <FlatList
                data={filteredSessions}
                keyExtractor={(item) => item.session_key}
                renderItem={renderSessionItem}
                contentContainerStyle={styles.sessionListContent}
                ListFooterComponent={renderSessionFooter}
                ListEmptyComponent={
                  <View style={styles.drawerEmpty}>
                    <Text style={styles.drawerEmptyIcon}>🗂️</Text>
                    <Text style={styles.drawerEmptyText}>
                      {sessionSearchQuery.trim() ? '没有匹配的会话' : '还没有历史会话'}
                    </Text>
                  </View>
                }
              />
            )}
          </SafeAreaView>
        </Animated.View>
      </View>
    </Modal>
  );

  const renderRenameSessionModal = () => (
    <Modal
      transparent
      visible={Boolean(renameSessionTarget)}
      animationType="fade"
      onRequestClose={closeRenameSessionModal}
    >
      <View style={styles.renameModal}>
        <Pressable style={styles.renameModalOverlay} onPress={closeRenameSessionModal} />
        <KeyboardAvoidingView
          behavior={Platform.OS === 'ios' ? 'padding' : undefined}
          style={styles.renameModalCenter}
        >
          <View style={styles.renamePanel}>
            <Text style={styles.renameTitle}>修改会话标题</Text>
            <Text style={styles.renameSubtitle} numberOfLines={2}>
              {renameSessionTarget ? getSessionTitle(renameSessionTarget) : ''}
            </Text>
            <TextInput
              style={styles.renameInput}
              value={renameSessionTitle}
              onChangeText={setRenameSessionTitle}
              placeholder="输入新的会话标题"
              placeholderTextColor={theme.colors.textTertiary}
              maxLength={80}
              autoFocus
            />
            <View style={styles.renameActions}>
              <TouchableOpacity
                style={styles.renameGhostButton}
                onPress={closeRenameSessionModal}
                disabled={isRenamingSession}
              >
                <Text style={styles.renameGhostButtonText}>取消</Text>
              </TouchableOpacity>
              <TouchableOpacity
                style={[
                  styles.renamePrimaryButton,
                  (isRenamingSession || !renameSessionTitle.trim()) && styles.renamePrimaryButtonDisabled,
                ]}
                onPress={() => void handleRenameSession()}
                disabled={isRenamingSession || !renameSessionTitle.trim()}
              >
                {isRenamingSession ? (
                  <ActivityIndicator size="small" color="#fff" />
                ) : (
                  <Text style={styles.renamePrimaryButtonText}>保存</Text>
                )}
              </TouchableOpacity>
            </View>
          </View>
        </KeyboardAvoidingView>
      </View>
    </Modal>
  );

  const renderModelPickerModal = () => (
    <Modal
      transparent
      visible={isModelPickerVisible}
      animationType="fade"
      onRequestClose={closeModelPicker}
    >
      <View style={styles.modelModal}>
        <Pressable style={styles.modelModalOverlay} onPress={closeModelPicker} />
        <View style={styles.modelPanel}>
          <View style={styles.modelPanelHeader}>
            <View style={styles.modelPanelHeaderCopy}>
              <Text style={styles.modelPanelTitle}>切换模型</Text>
              <Text style={styles.modelPanelSubtitle} numberOfLines={2}>
                选择后会立即向当前会话发送切换指令
              </Text>
            </View>
            <TouchableOpacity style={styles.modelPanelClose} onPress={closeModelPicker}>
              <Text style={styles.modelPanelCloseText}>✕</Text>
            </TouchableOpacity>
          </View>

          {isModelListLoading || isModelSwitching ? (
            <View style={styles.modelPanelState}>
              <ActivityIndicator size="small" color={theme.colors.primary} />
              <Text style={styles.modelPanelStateText}>
                {isModelSwitching ? '切换模型中...' : '加载模型列表中...'}
              </Text>
            </View>
          ) : modelListError ? (
            <View style={styles.modelPanelState}>
              <Text style={styles.modelPanelErrorText}>{modelListError}</Text>
              <PillButton
                label="重试"
                onPress={() => void loadRemoteInstanceModels({ force: true })}
                theme={theme}
                variant="primary"
                size="sm"
              />
            </View>
          ) : !sortedRemoteInstanceModels.length ? (
            <View style={styles.modelPanelState}>
              <Text style={styles.modelPanelStateText}>
                当前实例还没有绑定模型，将回退到服务端默认模型。
              </Text>
            </View>
          ) : (
            <ScrollView
              style={styles.modelList}
              contentContainerStyle={styles.modelListContent}
              showsVerticalScrollIndicator={false}
            >
              {sortedRemoteInstanceModels.map((model) => {
                const badge = resolveChatModelBadge(model, currentModelFullName);
                const isCurrent = Boolean(badge?.includes('当前'));

                return (
                  <TouchableOpacity
                    key={model.id}
                    style={[styles.modelOption, isCurrent && styles.modelOptionActive]}
                    onPress={() => handleSelectModel(model.fullName)}
                    disabled={isModelSwitching}
                    activeOpacity={0.78}
                  >
                    <View style={styles.modelOptionCopy}>
                      <Text style={styles.modelOptionTitle} numberOfLines={1}>
                        {getChatModelDisplayName(model)}
                      </Text>
                      <Text style={styles.modelOptionSubtitle} numberOfLines={2}>
                        {formatChatModelLabel(model)}
                      </Text>
                    </View>
                    <View style={styles.modelOptionMeta}>
                      {!modelSupportsImageInput(model) ? (
                        <Text style={styles.modelOptionCapability}>文本</Text>
                      ) : null}
                      {badge ? (
                        <View style={[styles.modelOptionBadge, isCurrent && styles.modelOptionBadgeActive]}>
                          <Text style={[styles.modelOptionBadgeText, isCurrent && styles.modelOptionBadgeTextActive]}>
                            {badge}
                          </Text>
                        </View>
                      ) : null}
                    </View>
                  </TouchableOpacity>
                );
              })}
            </ScrollView>
          )}
        </View>
      </View>
    </Modal>
  );

  const renderImagePreview = () => (
    <Modal
      transparent
      visible={Boolean(imagePreview)}
      animationType="fade"
      onRequestClose={() => setImagePreview(null)}
    >
      <View style={styles.imagePreviewModal}>
        <Pressable style={styles.imagePreviewOverlay} onPress={() => setImagePreview(null)} />
        <View style={styles.imagePreviewPanel}>
          <View style={styles.imagePreviewHeader}>
            <Text style={styles.imagePreviewTitle} numberOfLines={1}>
              {imagePreview?.name || '图片预览'}
            </Text>
            <TouchableOpacity
              style={styles.imagePreviewClose}
              onPress={() => setImagePreview(null)}
            >
              <Text style={styles.imagePreviewCloseText}>✕</Text>
            </TouchableOpacity>
          </View>
          {imagePreview?.source ? (
            <Image source={imagePreview.source} style={styles.imagePreviewImage} resizeMode="contain" />
          ) : null}
        </View>
      </View>
    </Modal>
  );

  return (
    <KeyboardAvoidingView
      behavior={Platform.OS === 'ios' ? 'padding' : undefined}
      enabled={Platform.OS === 'ios'}
      style={styles.container}
      keyboardVerticalOffset={0}
    >
      {/* 顶部 Shell 信息 */}
      <SafeAreaView edges={['top']} style={styles.headerSafeArea}>
        <View style={styles.header}>
          <View style={styles.headerTop}>
            <IconButton
              icon="‹"
              onPress={handleGoBack}
              theme={theme}
              variant="ghost"
              style={styles.headerNavButton}
              iconStyle={styles.headerNavIcon}
            />
            <View style={styles.headerCenter}>
              <TouchableOpacity
                style={styles.headerTitleWrap}
                onPress={openSessionDrawer}
                activeOpacity={0.7}
              >
                <Text style={styles.headerTitle} numberOfLines={1}>
                  {currentSessionTitle || shellName || '新会话'}
                </Text>
                <Text style={styles.headerTitleArrow}>▾</Text>
              </TouchableOpacity>
              {shell && (
                <StatusBadge
                  label={headerStatus.text}
                  theme={theme}
                  color={headerStatus.color}
                  style={styles.headerStatusBadge}
                  textStyle={styles.headerStatusText}
                />
              )}
            </View>
            <View style={styles.headerActions}>
              <IconButton
                icon="📁"
                onPress={openFileBrowser}
                theme={theme}
                variant="ghost"
                style={styles.headerActionButton}
              />
            </View>
          </View>
        </View>
      </SafeAreaView>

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
            isTraceExpanded={expandedTraceMessageIds.includes(String(item.id))}
            theme={theme}
            shellId={shellId}
            onOpenAttachment={handleOpenAttachment}
            onToggleTrace={isRuntimeTraceMessage(item) ? () => toggleTraceMessage(String(item.id)) : undefined}
          />
        )}
        style={styles.messagesList}
        contentContainerStyle={[
          styles.messagesContainer,
          {
            paddingBottom: composerHeight + androidKeyboardOffset + Math.max(insets.bottom, theme.spacing.sm) + theme.spacing.lg,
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
          cancelPendingScrollToBottom();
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
          if (shouldAutoScrollMessageViewport({
            hasInitialScroll: hasInitialScrollRef.current,
            autoScrollEnabled: autoScrollEnabledRef.current,
            isStreaming,
          })) {
            scrollToBottom(isStreaming ? false : hasInitialScrollRef.current);
          }
        }}
        onLayout={() => {
          if (shouldAutoScrollMessageViewport({
            hasInitialScroll: hasInitialScrollRef.current,
            autoScrollEnabled: autoScrollEnabledRef.current,
            isStreaming,
          })) {
            scrollToBottom(false);
          }
        }}
        ListEmptyComponent={renderMessageListEmpty}
      />

      {/* 输入区域 */}
      <View
        pointerEvents="box-none"
        style={[
          styles.inputDock,
          { bottom: androidKeyboardOffset },
        ]}
      >
        {renderInput()}
      </View>

      {renderSessionDrawer()}
      {renderRenameSessionModal()}
      {renderModelPickerModal()}
      {renderImagePreview()}
    </KeyboardAvoidingView>
  );
}

const createStyles = (theme) => StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: theme.colors.surface,
  },
  headerSafeArea: {
    backgroundColor: theme.colors.surface,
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
    width: 32,
    alignItems: 'flex-start',
    borderWidth: 0,
  },
  headerNavIcon: {
    fontSize: 28,
    lineHeight: 28,
    color: theme.colors.text,
    marginTop: -2,
  },
  headerCenter: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    minWidth: 0,
    paddingHorizontal: theme.spacing.sm,
  },
  headerTitleWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    flexShrink: 1,
  },
  headerTitle: {
    ...theme.typography.body,
    fontWeight: '600',
    color: theme.colors.text,
    flexShrink: 1,
  },
  headerTitleArrow: {
    fontSize: 16,
    color: theme.colors.textSecondary,
    marginLeft: 4,
  },
  headerStatusBadge: {
    marginLeft: theme.spacing.sm,
    flexShrink: 0,
    backgroundColor: 'transparent',
    borderWidth: 0,
  },
  headerStatusText: {
    ...theme.typography.caption,
    flexShrink: 1,
  },
  headerActions: {
    width: 32,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'flex-end',
  },
  headerActionButton: {
    borderWidth: 0,
  },
  messagesList: {
    flex: 1,
  },
  messagesContainer: {
    paddingHorizontal: theme.spacing.md,
    paddingTop: theme.spacing.sm,
    flexGrow: 1,
  },
  emptyMessages: {
    flex: 1,
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: theme.spacing.xl * 2,
    paddingHorizontal: theme.spacing.lg,
  },
  emptyMessagesIcon: {
    fontSize: 44,
    marginBottom: theme.spacing.sm,
  },
  emptyMessagesTitle: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
    marginTop: theme.spacing.sm,
  },
  emptyMessagesSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    textAlign: 'center',
    marginTop: theme.spacing.xs,
  },
  inputDock: {
    position: 'absolute',
    left: 0,
    right: 0,
    bottom: 0,
  },
  inputShell: {
    backgroundColor: 'transparent',
    paddingHorizontal: theme.spacing.md,
    paddingTop: theme.spacing.sm,
  },
  composerToolbar: {
    flexDirection: 'row',
    alignItems: 'center',
    flexWrap: 'wrap',
    gap: theme.spacing.sm,
    marginBottom: theme.spacing.sm,
  },
  toolStatus: {
    flexDirection: 'row',
    alignItems: 'center',
    marginLeft: 'auto',
  },
  toolStatusText: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginLeft: 6,
  },
  toolStatusTextStandalone: {
    marginLeft: 0,
  },
  pendingAttachmentsRow: {
    paddingBottom: theme.spacing.sm,
  },
  pendingAttachmentCard: {
    flexDirection: 'row',
    alignItems: 'center',
    width: 220,
    marginRight: theme.spacing.sm,
    padding: theme.spacing.sm,
    borderRadius: theme.borderRadius.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.background,
  },
  pendingAttachmentImage: {
    width: 44,
    height: 44,
    borderRadius: theme.borderRadius.md,
    marginRight: theme.spacing.sm,
    backgroundColor: theme.colors.surfaceVariant,
  },
  pendingAttachmentIconWrap: {
    width: 44,
    height: 44,
    borderRadius: theme.borderRadius.md,
    marginRight: theme.spacing.sm,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  pendingAttachmentIcon: {
    fontSize: 20,
  },
  pendingAttachmentInfo: {
    flex: 1,
    minWidth: 0,
  },
  pendingAttachmentName: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  pendingAttachmentMeta: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  pendingAttachmentRemove: {
    marginLeft: theme.spacing.xs,
    width: 24,
    height: 24,
    borderRadius: 12,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  pendingAttachmentRemoveText: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    fontWeight: '700',
  },
  inputContainer: {
    flexDirection: 'row',
    alignItems: 'flex-end',
    paddingHorizontal: theme.spacing.xs,
    paddingVertical: theme.spacing.xs,
    backgroundColor: theme.colors.background,
    borderRadius: 24,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  attachButton: {
    width: 36,
    height: 36,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: Platform.OS === 'ios' ? 2 : 0,
  },
  attachButtonText: {
    fontSize: 24,
    color: theme.colors.textSecondary,
    marginTop: -2,
  },
  input: {
    flex: 1,
    minHeight: COMPOSER_MIN_INPUT_HEIGHT,
    maxHeight: COMPOSER_MAX_INPUT_HEIGHT,
    paddingHorizontal: theme.spacing.xs,
    fontSize: theme.typography.body.fontSize,
    lineHeight: 20,
    color: theme.colors.text,
    backgroundColor: 'transparent',
  },
  inputSingleLine: {
    paddingTop: Platform.OS === 'ios' ? 8 : 0,
    paddingBottom: Platform.OS === 'ios' ? 8 : 0,
  },
  inputExpanded: {
    paddingTop: Platform.OS === 'ios' ? 8 : 6,
    paddingBottom: Platform.OS === 'ios' ? 8 : 6,
  },
  sendButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    backgroundColor: theme.colors.primary,
    justifyContent: 'center',
    alignItems: 'center',
    marginLeft: theme.spacing.xs,
    marginBottom: Platform.OS === 'ios' ? 2 : 0,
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
  sessionDrawerModal: {
    justifyContent: 'flex-start',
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
  sessionDrawerPanel: {
    flex: 1,
    maxWidth: 360,
    borderRightWidth: 1,
    shadowColor: '#000',
    shadowOffset: { width: 4, height: 0 },
    shadowOpacity: 0.15,
    shadowRadius: 10,
    elevation: 8,
  },
  drawerSafeArea: {
    flex: 1,
    backgroundColor: theme.colors.surface,
  },
  drawerHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  drawerHeaderText: {
    flex: 1,
    paddingRight: theme.spacing.sm,
  },
  drawerTitle: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
  },
  drawerPath: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  drawerCloseIcon: {
    fontSize: 16,
    lineHeight: 16,
  },
  drawerToolbar: {
    flexDirection: 'row',
    gap: theme.spacing.sm,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  sessionToolbar: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
    gap: theme.spacing.sm,
  },
  sessionSearchWrap: {
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
    backgroundColor: theme.colors.surface,
  },
  sessionSearchInput: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    backgroundColor: theme.colors.background,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.borderRadius.md,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
  },
  sessionSearchMeta: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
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
  drawerListContent: {
    paddingBottom: theme.spacing.xl,
  },
  sessionListContent: {
    paddingBottom: theme.spacing.xl,
  },
  sessionItem: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  sessionItemActive: {
    backgroundColor: `${theme.colors.primary}12`,
  },
  sessionItemMain: {
    flex: 1,
  },
  sessionItemContent: {
    flex: 1,
    minWidth: 0,
    paddingRight: theme.spacing.sm,
  },
  sessionItemTitle: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
  },
  sessionItemMeta: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  sessionActions: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.xs,
  },
  sessionActionButton: {
    paddingHorizontal: 4,
    paddingVertical: 4,
  },
  sessionActionText: {
    fontSize: 16,
  },
  sessionFooter: {
    alignItems: 'center',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.md,
  },
  sessionFooterText: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
  },
  renameModal: {
    flex: 1,
  },
  renameModalOverlay: {
    ...StyleSheet.absoluteFillObject,
    backgroundColor: 'rgba(15, 23, 42, 0.52)',
  },
  renameModalCenter: {
    flex: 1,
    justifyContent: 'center',
    paddingHorizontal: theme.spacing.lg,
  },
  renamePanel: {
    backgroundColor: theme.colors.surface,
    borderRadius: theme.borderRadius.xl,
    padding: theme.spacing.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
  },
  renameTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  renameSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
    marginBottom: theme.spacing.md,
  },
  renameInput: {
    ...theme.typography.body,
    color: theme.colors.text,
    backgroundColor: theme.colors.background,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.borderRadius.md,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
  },
  renameActions: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
    marginTop: theme.spacing.md,
    gap: theme.spacing.sm,
  },
  renameGhostButton: {
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.md,
    backgroundColor: theme.colors.surfaceVariant,
  },
  renameGhostButtonText: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  renamePrimaryButton: {
    minWidth: 88,
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.sm,
    borderRadius: theme.borderRadius.md,
    backgroundColor: theme.colors.primary,
    alignItems: 'center',
  },
  renamePrimaryButtonDisabled: {
    opacity: 0.6,
  },
  renamePrimaryButtonText: {
    ...theme.typography.bodySmall,
    color: '#fff',
    fontWeight: '700',
  },
  modelModal: {
    flex: 1,
    justifyContent: 'flex-end',
  },
  modelModalOverlay: {
    ...StyleSheet.absoluteFillObject,
    backgroundColor: 'rgba(15, 23, 42, 0.52)',
  },
  modelPanel: {
    backgroundColor: theme.colors.surface,
    borderTopLeftRadius: theme.borderRadius.xl,
    borderTopRightRadius: theme.borderRadius.xl,
    borderWidth: 1,
    borderColor: theme.colors.border,
    paddingHorizontal: theme.spacing.lg,
    paddingTop: theme.spacing.lg,
    paddingBottom: theme.spacing.lg + 4,
    maxHeight: '72%',
  },
  modelPanelHeader: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    marginBottom: theme.spacing.md,
  },
  modelPanelHeaderCopy: {
    flex: 1,
    minWidth: 0,
    paddingRight: theme.spacing.md,
  },
  modelPanelTitle: {
    ...theme.typography.h3,
    color: theme.colors.text,
  },
  modelPanelSubtitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    marginTop: theme.spacing.xs,
  },
  modelPanelClose: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  modelPanelCloseText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    fontWeight: '700',
  },
  modelPanelState: {
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: theme.spacing.xl,
    gap: theme.spacing.sm,
  },
  modelPanelStateText: {
    ...theme.typography.bodySmall,
    color: theme.colors.textSecondary,
    textAlign: 'center',
  },
  modelPanelErrorText: {
    ...theme.typography.bodySmall,
    color: theme.colors.error,
    textAlign: 'center',
  },
  modelList: {
    flexGrow: 0,
  },
  modelListContent: {
    paddingBottom: theme.spacing.sm,
    gap: theme.spacing.sm,
  },
  modelOption: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.md,
    borderRadius: theme.borderRadius.lg,
    borderWidth: 1,
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.background,
    gap: theme.spacing.sm,
  },
  modelOptionActive: {
    borderColor: `${theme.colors.primary}55`,
    backgroundColor: `${theme.colors.primary}12`,
  },
  modelOptionCopy: {
    flex: 1,
    minWidth: 0,
  },
  modelOptionTitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  modelOptionSubtitle: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  modelOptionMeta: {
    alignItems: 'flex-end',
    gap: theme.spacing.xs,
    maxWidth: 112,
  },
  modelOptionCapability: {
    ...theme.typography.caption,
    color: theme.colors.warning,
  },
  modelOptionBadge: {
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: 4,
    borderRadius: 999,
    backgroundColor: theme.colors.surfaceVariant,
  },
  modelOptionBadgeActive: {
    backgroundColor: theme.colors.primary,
  },
  modelOptionBadgeText: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    fontWeight: '700',
  },
  modelOptionBadgeTextActive: {
    color: '#fff',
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
  imagePreviewModal: {
    flex: 1,
    backgroundColor: 'rgba(3, 7, 18, 0.82)',
    justifyContent: 'center',
    padding: theme.spacing.lg,
  },
  imagePreviewOverlay: {
    ...StyleSheet.absoluteFillObject,
  },
  imagePreviewPanel: {
    borderRadius: theme.borderRadius.xl,
    backgroundColor: theme.colors.surface,
    overflow: 'hidden',
    maxHeight: '86%',
  },
  imagePreviewHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: theme.spacing.md,
    paddingVertical: theme.spacing.md,
    borderBottomWidth: 1,
    borderBottomColor: theme.colors.border,
  },
  imagePreviewTitle: {
    ...theme.typography.body,
    color: theme.colors.text,
    fontWeight: '700',
    flex: 1,
    paddingRight: theme.spacing.md,
  },
  imagePreviewClose: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  imagePreviewCloseText: {
    color: theme.colors.textSecondary,
    fontWeight: '700',
  },
  imagePreviewImage: {
    width: '100%',
    minHeight: 240,
    maxHeight: 520,
    backgroundColor: theme.colors.background,
  },
});

const createBubbleStyles = (theme) => StyleSheet.create({
  container: {
    width: '100%',
    flexDirection: 'row',
    alignItems: 'flex-start',
    marginBottom: theme.spacing.sm,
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
  systemAvatar: {
    backgroundColor: theme.colors.primarySoft,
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
  systemAvatarText: {
    color: theme.colors.primaryDark,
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
  systemAuthor: {
    color: theme.colors.info,
  },
  time: {
    ...theme.typography.caption,
    color: theme.colors.textTertiary,
    marginLeft: theme.spacing.sm,
  },
  card: {
    alignSelf: 'stretch',
    paddingHorizontal: theme.spacing.sm,
    paddingVertical: theme.spacing.sm,
    flexShrink: 1,
    overflow: 'hidden',
  },
  assistantCard: {
    backgroundColor: theme.colors.surface,
  },
  systemCard: {
    backgroundColor: theme.colors.background,
    borderWidth: 1,
    borderColor: theme.colors.border,
    borderRadius: theme.borderRadius.lg,
  },
  userCard: {
    backgroundColor: `${theme.colors.primary}14`,
  },
  messageText: {
    color: theme.colors.text,
    fontSize: theme.typography.body.fontSize,
    lineHeight: 22,
    flexShrink: 1,
  },
  attachmentList: {
    marginTop: theme.spacing.sm,
    gap: theme.spacing.sm,
  },
  attachmentCard: {
    flexDirection: 'row',
    alignItems: 'center',
    padding: theme.spacing.sm,
    borderRadius: theme.borderRadius.md,
    borderWidth: 1,
    borderColor: theme.colors.border,
    backgroundColor: theme.colors.background,
  },
  attachmentPreviewImage: {
    width: 56,
    height: 56,
    borderRadius: theme.borderRadius.md,
    marginRight: theme.spacing.sm,
    backgroundColor: theme.colors.surfaceVariant,
  },
  attachmentIconContainer: {
    width: 56,
    height: 56,
    borderRadius: theme.borderRadius.md,
    marginRight: theme.spacing.sm,
    alignItems: 'center',
    justifyContent: 'center',
    backgroundColor: theme.colors.surfaceVariant,
  },
  attachmentIcon: {
    fontSize: 24,
  },
  attachmentContent: {
    flex: 1,
    minWidth: 0,
  },
  attachmentName: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  attachmentMeta: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
  },
  traceToggle: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: theme.spacing.sm,
  },
  traceSummaryBody: {
    flex: 1,
    minWidth: 0,
  },
  traceSummaryTitle: {
    ...theme.typography.bodySmall,
    color: theme.colors.text,
    fontWeight: '700',
  },
  traceSummaryDetail: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    marginTop: 2,
    lineHeight: 18,
  },
  traceExpandedHeader: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    marginBottom: theme.spacing.xs,
  },
  traceExpandedHint: {
    ...theme.typography.caption,
    color: theme.colors.textSecondary,
    fontWeight: '700',
  },
  traceToggleText: {
    ...theme.typography.caption,
    color: theme.colors.info,
    fontWeight: '700',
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
